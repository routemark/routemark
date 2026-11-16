"""Sweep 1, false alarms: every rule that can block a merge, over real code that holds no secrets.

    env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/false_alarms.py [ROOT ...] [--list]

The file scan (`credentials.scan`, the one `judge` blocks a merge on) is run over each ROOT. With no
ROOT it is the interpreter's own site-packages: third-party code, where a hit is a false alarm by
construction (apart from a test fixture that holds a key on purpose, which shows up as a hit on a
rule that knows a key by its own form and is worth reading once). The output is a rate, hits per
10,000 lines, by kind of hit, by file type and by the SHAPE of the value the rule read: a call, an
attribute path, an identifier, a quoted literal, or other.

A value is NEVER printed: the shape is worked out here and only its name is kept. It gates nothing;
a person reads it once per release. Aim: close to none.
"""

from __future__ import annotations

import argparse
import collections
import os
import re
import site
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src"))

from routemark import credentials  # noqa: E402

ASSIGNMENTS = {"password assignment", "token assignment", "API key assignment", "secret assignment",
               "cloud access key secret"}
A_PATH = re.compile(r"[A-Za-z_$][\w$]*(?:(?:\?\.|\.|->|::)[A-Za-z_$][\w$]*|\[[^\]]*\])+[,;)]*")
AN_IDENTIFIER = re.compile(r"[A-Za-z_$][\w$]*[,;)]*")


def type_of(path: str) -> str:
    name = Path(path).name
    return Path(name).suffix.lower() or name


def shape_of(kind: str, line: str) -> str:
    """What the value looked like, by name only. The value itself never leaves this function."""
    if kind.endswith("in a file name"):
        return "file name"
    if kind not in ASSIGNMENTS:
        return "own-form rule (a key, a JWT, a URL's login: no value shape read)"
    rules = getattr(credentials, "_IN_FILES", None)
    if rules is None:
        return "unknown (the rules moved: update this script)"
    for _, found, begins, ends in credentials._matched(line, rules):
        if found != kind:
            continue
        value, before = line[begins:ends], line[:begins].rstrip()
        if before.endswith(("'", '"')):
            return "quoted literal"
        if "(" in value:
            return "call"
        if AN_IDENTIFIER.fullmatch(value):
            return "identifier"
        if A_PATH.fullmatch(value):
            return "attribute path"
        return "other"
    return "unknown (line not found again)"


def lines_in(root: Path) -> tuple[int, int, collections.Counter]:
    """Lines and files the scan reads under root, and lines by file type. Mirrors what the scan skips."""
    lines, files, by_type = 0, 0, collections.Counter()
    for here, names, entries in os.walk(root):
        names[:] = [n for n in names if n not in credentials.EXCLUDED_DIRECTORY_NAMES]
        for entry in entries:
            path = Path(here, entry)
            try:
                if path.is_symlink() or not path.is_file() or path.stat().st_size > credentials.MAX_SCAN_BYTES:
                    continue
                data = path.read_bytes()
            except OSError:
                continue
            if b"\0" in data[:8192]:
                continue
            files += 1
            lines += data.count(b"\n")
            by_type[type_of(entry)] += data.count(b"\n")
    return lines, files, by_type


def table(title: str, counts: collections.Counter, lines: int, by_type_lines: collections.Counter | None = None) -> None:
    print(f"\n{title}\n\n| | hits | per 10,000 lines |\n|---|---:|---:|")
    for name, count in counts.most_common():
        base = by_type_lines[name] if by_type_lines is not None else lines
        print(f"| {name} | {count} | {10000 * count / base:.2f} |" if base else f"| {name} | {count} | - |")


def main() -> None:
    ask = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ask.add_argument("roots", nargs="*", help="directories of code to scan (default: this interpreter's site-packages)")
    ask.add_argument("--list", action="store_true", help="also list every hit as path:line kind shape (never a value)")
    args = ask.parse_args()
    roots = [Path(r) for r in args.roots] or [Path(p) for p in dict.fromkeys(site.getsitepackages())]
    total_lines = total_files = 0
    kinds, types, shapes, per_file = (collections.Counter() for _ in range(4))
    by_type_lines, incomplete, listing = collections.Counter(), 0, []
    for root in roots:
        scan = credentials.scan(root)
        n, files, by_type = lines_in(root)
        total_lines, total_files, by_type_lines = total_lines + n, total_files + files, by_type_lines + by_type
        incomplete += len(scan["unscanned"])
        for hit in scan["hits"]:
            text = ""
            try:
                if hit["line"] > 0:
                    text = (root / hit["path"]).read_text(errors="replace").splitlines()[hit["line"] - 1]
            except (OSError, IndexError):
                pass  # a redacted name, or a file that moved: the shape is then unknown, not guessed
            shape = shape_of(hit["kind"], text)
            kinds[hit["kind"]] += 1
            types[type_of(hit["path"])] += 1
            shapes[shape] += 1
            per_file[f"{root.name}/{hit['path']}"] += 1
            listing.append(f"{root.name}/{hit['path']}:{hit['line']} {hit['kind']} / {shape}")
    hits = sum(kinds.values())
    print(f"# False alarms\n\nRoots: {', '.join(str(r) for r in roots)}")
    print(f"\nFiles read: {total_files}. Lines: {total_lines}. Hits: {hits}. "
          f"Rate: {10000 * hits / total_lines if total_lines else 0:.2f} per 10,000 lines. "
          f"Files the scan could not read (unscanned): {incomplete}.")
    table("## By kind", kinds, total_lines)
    table("## By file type", types, total_lines, by_type_lines)
    table("## By shape of the value", shapes, total_lines)
    print("\n## Files with most hits\n\n| file | hits |\n|---|---:|")
    for name, count in per_file.most_common(10):
        print(f"| {name} | {count} |")
    if args.list:
        print("\n## Every hit\n")
        print("\n".join(listing))


if __name__ == "__main__":
    main()
