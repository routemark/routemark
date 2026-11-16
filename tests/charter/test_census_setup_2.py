"""SETUP-2, read off the source: no code path takes a credential's value.

SETUP-2 is a guarantee -- "the user gives the credential to the harness's own
login. Routemark never sees, stores or passes its value" -- and today it holds
because nothing reads one, not because anything stops someone adding
`--api-key` "for convenience". These three scans are that stop. Like the rest
of the census they are tripwires for an honest mistake: they cannot see a
credential dressed as something else, and review covers that.

SETUP-2's one exception (the founder, 2026-10-19, ROU-186): on a sandboxed
project Routemark's proxy reads an API key the user exported and puts it on a
delegate's request to that key's own provider. One file may read a key from the
environment, `THE_PROXY`; the other two scans still cover it, and every other
file reading one is still an offence.

Only the package's own Python is scanned. A shipped skill tells the user how to
give a harness its login, in words, and says nothing to Routemark.

Written in `tests/guarantees/` until the founder accepts it (Q-9). To move it:
`git mv tests/guarantees/test_census_setup_2.py tests/charter/` and nothing
else. No import changes: `conftest` and its helpers are found from this file's
own directory once it lives beside them, and the `sys.path` line below is then
merely redundant.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "charter"))  # the census's own helpers, the founder's

from conftest import package_dir, parsed_sources  # noqa: E402

# An option string that would take a credential's VALUE. `--clear-credential`
# is deliberately not caught: it takes `N:REASON`, the number of a credential
# FINDING the user is clearing and why, so the suffixes below stop short of
# `-credential` while the bare `--credential` is still an offence.
CREDENTIAL_OPTIONS = {"--api-key", "--apikey", "--token", "--password", "--secret", "--key", "--credential"}
CREDENTIAL_OPTION_SUFFIXES = ("-api-key", "-token", "-password", "-secret")
# The name of an environment variable that would hold one. Token COUNTS are
# never read this way, and a dest or a metavar (`--estimate TOKENS`) is not an
# option string.
CREDENTIAL_VARIABLE_SUFFIXES = ("_API_KEY", "_TOKEN", "_SECRET", "_PASSWORD", "_CREDENTIALS")
# A harness's own credential store. Routemark never reads, copies or names one.
CREDENTIAL_STORES = {"auth.json", ".netrc", "credentials.json"}
# SETUP-2's one exception: the proxy, the one file that may read a key from the
# environment, by its place in the package (the founder, 2026-10-19, ROU-186).
THE_PROXY = Path("proxy.py")

SETUP_2 = ("SETUP-2: the user gives a credential to the harness's own login. "
           "Routemark never sees, stores or passes its value; only its proxy "
           "carries an exported API key, to that key's own provider.")


def _names_a_credential(option: str) -> bool:
    return option in CREDENTIAL_OPTIONS or option.endswith(CREDENTIAL_OPTION_SUFFIXES)


def _variable_read(node) -> str | None:
    """The literal name of the environment variable this node reads, or None.

    `os.environ.items()` reads no name and is not a read of a credential: a
    harness is started with the user's own environment, which is how it finds
    its own login, and SETUP-2 allows exactly that.
    """
    if isinstance(node, ast.Subscript):
        if getattr(node.value, "attr", getattr(node.value, "id", None)) != "environ":
            return None
        named = node.slice
    elif isinstance(node, ast.Call):
        called = getattr(node.func, "attr", getattr(node.func, "id", None))
        on = getattr(node.func, "value", None)
        environ = getattr(on, "attr", getattr(on, "id", None)) == "environ"
        if not (called == "getenv" or (called == "get" and environ)) or not node.args:
            return None
        named = node.args[0]
    else:
        return None
    return named.value if isinstance(named, ast.Constant) and isinstance(named.value, str) else None


def test_no_option_takes_a_credential():
    """An argparse option named like a credential would put a value on the command line."""
    assert not _names_a_credential("--estimate"), "a token count is not a credential"
    assert not _names_a_credential("--clear-credential"), "that flag names a finding to clear, not a value"
    offences = []
    for path, tree in parsed_sources():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "add_argument":
                for given in node.args:
                    if (isinstance(given, ast.Constant) and isinstance(given.value, str)
                            and given.value.startswith("-") and _names_a_credential(given.value)):
                        offences.append(f"{path.name}:{node.lineno} declares {given.value}. {SETUP_2}")
    assert not offences, offences


def test_no_credential_is_read_from_the_environment():
    """Reading a named credential variable is Routemark seeing the value."""
    assert _variable_read(ast.parse("os.environ.items()").body[0].value) is None, (
        "passing the whole environment on to a harness is not reading a credential"
    )
    offences = []
    for path, tree in parsed_sources():
        if path.relative_to(package_dir()) == THE_PROXY:
            continue
        for node in ast.walk(tree):
            named = _variable_read(node)
            if named and named.upper().endswith(CREDENTIAL_VARIABLE_SUFFIXES):
                offences.append(f"{path.name}:{node.lineno} reads {named}. {SETUP_2}")
    assert not offences, offences


def test_no_harness_credential_store_is_named():
    """A harness's login file belongs to the harness. Naming one is the first step to reading it."""
    offences = []
    for path, tree in parsed_sources():
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if node.value.rsplit("/", 1)[-1] in CREDENTIAL_STORES:
                    offences.append(f"{path.name}:{node.lineno} names {node.value}. {SETUP_2}")
    assert not offences, offences
