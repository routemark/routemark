"""Track B of the setup round (ROU-204): the OpenCode skill and its report name Ollama Cloud beside the Kimi coding
plan, by what was measured and when.

The founder's 2 A of 2026-10-30: "the OpenCode proxy way for the Kimi coding plan, MEASURED and never trusted ...
Other providers one at a time, each with a real run." What was measured for the second provider, against a stand-in
and never Ollama itself: docs/reviews/setup-round-2026-11-02/MEASURE-O.md. His real run is his; nothing here says one
was made. Every sentence here is on WORDS-B.md for his yes.
"""

from __future__ import annotations

from routemark import skills
from routemark.harnesses import opencode

SHIPPED = skills.packaged_dir()
OPENCODE = SHIPPED / "routemark-opencode" / "SKILL.md"
OPENCODE_REPORT = SHIPPED / "routemark-opencode" / "REPORT.md"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _section(path, heading: str, level: str = "\n## ") -> str:
    text = path.read_text()
    assert "\n" + heading + "\n" in text, f"{path.parent.name}/{path.name} has no section {heading!r}"
    return _flat(text.split("\n" + heading + "\n", 1)[1].split(level, 1)[0])


def test_the_sandbox_section_names_ollama_cloud_beside_the_kimi_coding_plan():
    section = _section(OPENCODE, "## Inside a sandbox")
    assert ("Routemark's proxy keeps an exported key outside the fence for the Kimi coding plan and Ollama Cloud on "
            "OpenCode (`KIMI_API_KEY`, `OLLAMA_API_KEY`, \"Inside an image\" below), as it does for OpenRouter, "
            "Anthropic and OpenAI on Pi and Prime; any other provider's key is given to a sandboxed OpenCode delegate "
            "itself, where it can read it.") in section


def test_the_image_section_says_ollama_cloud_goes_the_same_way_and_what_was_measured():
    section = _section(OPENCODE, "## Inside an image")
    assert ("**Ollama Cloud goes through Routemark's proxy the same way.** With `OLLAMA_API_KEY` exported, a delegate "
            "on its models (provider `ollama-cloud`) is given a pass in that variable, and the proxy puts the real key "
            "on the requests to ollama.com alone.") in section
    assert ("Measured on OpenCode 2.1.3 (2026-11-02) against a stand-in for the provider, open in a private home: "
            "the requests reached the stand-in with the key in the pass's place, and the key and the pass were in no "
            "event of the stream. And on a real Ollama Cloud account inside a container (2026-11-09): 118 requests "
            "reached the proxy and went on to ollama.com, none refused, and the container held the pass, never the "
            "key.") in section
    kimi = section.index("**The Kimi coding plan goes through Routemark's proxy.**")
    assert kimi < section.index("**Ollama Cloud goes through Routemark's proxy the same way.**") < section.index(
        "**\"No request reached the proxy\" is a fact, not a cause.**"), "the second provider is not beside the first"


def test_the_skill_says_the_version_the_way_was_measured_on_as_the_adapter_records_it():
    """The version the skill names is the row's own (`measured_on`), never copied by hand from the first row."""
    assert opencode.through_the_proxy("ollama-cloud")["measured_on"] == "2.1.3"
    assert f"Measured on OpenCode {opencode.through_the_proxy('ollama-cloud')['measured_on']} (2026-11-02)" in \
        _section(OPENCODE, "## Inside an image")


def test_the_report_records_the_measurement_by_what_was_measured_and_when():
    heading = ("### Measured against a stand-in, 2026-11-02 (2.1.3 open in a private home, Ollama Cloud through the "
               "proxy, no provider called)")
    section = _section(OPENCODE_REPORT, heading, level="\n### ")
    assert "Nothing reached Ollama." in section
    assert ("So the proxy way's shape is the Kimi coding plan's with its own values: variable `OLLAMA_API_KEY`, "
            "upstream `https://ollama.com`, path `/v1`, header `Authorization`, prefix `Bearer `, the address in "
            "through `OPENCODE_CONFIG_CONTENT`.") in section
    assert ("`routemark try` printed \"The request came through Routemark's proxy: 2 request(s) reached it and went "
            "to ollama.com.\"") in section
    assert ("**A real run, 2026-11-09** (2.1.3 in a container from the python-node recipe's image, a real Ollama "
            "Cloud account") in section
    assert "Not shown by these runs: OpenCode 1.x." in section
    text = OPENCODE_REPORT.read_text()
    assert text.index("### Found by a real run, 2026-10-31 (2.1.3 in the Mac sandbox") < text.index(heading) < \
        text.index("### Read in OpenCode's source at 1.18.32"), "the measurement is not in its place by date"
