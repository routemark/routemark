"""Properties of the source itself. Protects DISC-4 and SETUP-3.

These are tripwires for an honest mistake, not proofs. Review covers the rest.
"""

from __future__ import annotations

import ast
import os

from conftest import package_dir, parsed_sources, source_files


def _words(node) -> str:
    """Identifiers and string constants under a node."""
    words = []
    for n in ast.walk(node):
        if isinstance(n, (ast.Name, ast.Attribute)):
            words.append(getattr(n, "id", "") or getattr(n, "attr", ""))
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            words.append(n.value)
    return " ".join(words).lower()


def test_nothing_compares_a_version():
    """DISC-4: a harness version is a fact recorded on a run. It is never compared."""
    offences = []
    for path, tree in parsed_sources():
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                module = getattr(node, "module", "") or ""
                imported = " ".join([module, *(a.name for a in node.names)]).lower()
                if "packaging" in imported or "distutils" in imported or "semver" in imported:
                    offences.append(f"{path.name}:{node.lineno} imports a version-comparison library")
            if isinstance(node, ast.Compare):
                identity = all(isinstance(op, (ast.Is, ast.IsNot)) for op in node.ops)
                membership = all(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops)
                # `"version" in record` asks whether a key exists; `version in SOMETHING` compares.
                key_exists = membership and isinstance(node.left, ast.Constant)
                subject = node.left if membership else node
                if not identity and not key_exists and "version" in _words(subject):
                    offences.append(
                        f"{path.name}:{node.lineno} compares a version. If this is not a harness's "
                        "version (the state home's layout, say), call it something other than a version."
                    )
    assert not offences, offences


def test_a_harness_is_named_only_inside_its_own_corner():
    """SETUP-3: adding a harness means adding a skill and a thin adapter, with no change to the rest."""
    root = package_dir()
    naming = [p for p in source_files() if "opencode" in p.read_text().lower()]
    if not naming:
        return
    corner = os.path.commonpath([str(p.parent) for p in naming])
    assert corner != str(root), (
        "OpenCode is named in the body of Routemark, not only in its own adapter: "
        f"{[str(p.relative_to(root)) for p in naming]}"
    )
