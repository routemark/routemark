"""Sweep 5, waiting on a person: every place Routemark makes the Controller stop and hand over.

    env PYTHONPATH=$PWD/src .venv/bin/python tests/support/sweeps/waits.py

Three lists, read-only, from the source and the docs:

  1. every `Refusal` site (counted the way tests/charter/test_census.py counts: places one is BUILT),
     with the requirement it names, that requirement's kind and the charter line it rests on;
  2. every `Problem` site whose next action is a person's (a heuristic on the words: "in person",
     "yourself", "the user", install, log in, and the like; the whole list of Problem sites is counted, and
     each flagged one is printed in full for a person to read), with the requirement its function names, if any;
  3. every sentence of the shipped skills (src/routemark/shipped) that tells the Controller to stop and ask
     or hand something over, with the requirement named beside it, if any.

"The charter line it rests on": a requirement of kind Guarantee "traces to the charter's guarantees list"
(docs/requirements.md, "How to read this"), which names no requirement ids, so the closest guarantee bullet
is found by the words they share and printed with its line number; a person confirms it. A requirement of
any other kind (Advice, Capability, Constraint) has no guarantee behind it: a wait built on one is the kind
this sweep exists to find ("Each must be a guarantee the charter names, or be removed"). Gates nothing.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src"))

from routemark import credentials  # noqa: E402

SRC = REPO / "src" / "routemark"
AN_ID = re.compile(r"\b[A-Z]{2,6}-\d+\b")
A_PERSON = re.compile(
    r"in person|yourself|hand(?:s|ed)? (?:it )?over|the user|user's|ask (?:the |your )?(?:user|founder|him|them)"
    r"|at a terminal|log in|sign in|\binstall|\bapprove|\bagree|move it aside|\bdelete |restart|\bedit ", re.I)
A_STOP_AND_ASK = re.compile(
    r"\bask (?:the user|them|him|her|once|first)|\bwait for (?:yes|the user|a person|their)|hand (?:it )?over"
    r"|in person|\bstop (?:here|there|and)\b|\band stop\b|theirs to (?:choose|run|decide)"
    r"|never (?:run|merge|clear|waive) (?:either|it|them)|\bthe user (?:must|decides|runs|agrees)"
    r"|needs? (?:the user|a person|his|her|their) (?:word|say|yes|agreement)", re.I)
STOPWORDS = set("which their there these those would could should about after before being where when while "
                "with from that this than then them they have been into only over such some what will your".split())


def cell(text: str, limit: int = 160) -> str:
    return credentials.redact(" ".join(text.split()))[:limit].replace("|", "\\|")


# --- what the requirements and the charter say --------------------------------------------------------

def requirements() -> dict[str, tuple[str, str]]:
    found = {}
    for line in (REPO / "docs" / "requirements.md").read_text().splitlines():
        row = re.match(r"\|\s*([A-Z]+-\d+)\s*\|(.*)\|\s*(Guarantee|Advice|Capability|Constraint)\s*\|", line)
        if row:
            found[row.group(1)] = (row.group(3), row.group(2).strip())
    return found


def charter_guarantees() -> list[tuple[int, str]]:
    """(line, text) of each bullet under "What Routemark guarantees", and of each thing "never automatic"."""
    lines, out, inside, bullet = (REPO / "CHARTER.md").read_text().splitlines(), [], False, None
    for number, line in enumerate(lines, start=1):
        if line.startswith("## "):
            inside = line.startswith("## What Routemark guarantees")
            bullet = None
        if inside and line.startswith("- "):
            bullet = [number, line[2:]]
            out.append(bullet)
        elif inside and bullet and line.strip():
            bullet[1] += " " + line.strip()
    for number, text in list(out):
        if text.startswith("Some things are never automatic"):
            for part in text.split(":", 1)[1].split(",")[:5]:
                out.append([number, "never automatic: " + part.strip(" .").removeprefix("and ")])
    return [(n, t) for n, t in out]


def closest_guarantee(text: str, bullets) -> str:
    """The guarantee bullet sharing the most words with the requirement, a word counting for less the more bullets hold it."""
    words = lambda s: {w[:5] for w in re.findall(r"[a-z]{4,}", s.lower()) if w not in STOPWORDS}  # noqa: E731
    mine, theirs = words(text.split(". ")[0]), [words(b[1]) for b in bullets]  # the requirement's first sentence: its claim
    weight = lambda w: 1 / sum(1 for t in theirs if w in t)  # noqa: E731
    scores = [sum(weight(w) for w in mine & t) for t in theirs]
    best = scores.index(max(scores))
    return (f"CHARTER.md:{bullets[best][0]} \"{cell(bullets[best][1], 70)}\" "
            f"({len(mine & theirs[best])} shared words{'; weak' if len(mine & theirs[best]) < 3 else ''})")


def rests_on(ids, reqs, bullets) -> str:
    known = [i for i in dict.fromkeys(ids) if i in reqs]
    if not known:
        return "no requirement named"
    parts = []
    for i in known[:3]:
        kind, text = reqs[i]
        parts.append(f"{i} ({kind}): " + (closest_guarantee(text, bullets) if kind == "Guarantee"
                                          else "NO GUARANTEE: the kind is " + kind))
    return "; ".join(parts)


# --- what the source builds ---------------------------------------------------------------------------

def text_of(node) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(p.value if isinstance(p, ast.Constant) else "{}" for p in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return text_of(node.left) + text_of(node.right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return text_of(node.func.value)
    return "<built at run time>"


def sites(name_of_class: str, also: tuple = ()):
    """(file:line, innermost function's name, the text beside the call and the function's docstring, the call's args)
    for each place the class is BUILT."""
    classes = {name_of_class}
    trees = [(p, ast.parse(p.read_text())) for p in sorted(SRC.rglob("*.py"))]
    for _ in range(3):  # subclasses, as the census reads them
        for _, tree in trees:
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and {getattr(b, "id", None) for b in node.bases} & classes:
                    classes.add(node.name)
    classes |= set(also)  # helpers that build a Problem's words for someone else to raise

    def walk(node, function, source, path):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function = node
        if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", None)) in classes:
            lines = source.splitlines()
            near = "\n".join(lines[max(0, node.lineno - 9):(node.end_lineno or node.lineno) + 2])  # what sits beside it
            doc = (ast.get_docstring(function) or "") if function else ""
            yield (f"{path.relative_to(SRC)}:{node.lineno}", function.name if function else "<module>",
                   near + "\n" + doc, node.args)
        for child in ast.iter_child_nodes(node):
            yield from walk(child, function, source, path)

    for path, tree in trees:
        yield from walk(tree, None, path.read_text(), path)


def refusals(reqs, bullets) -> None:
    rows = []
    for where, function, whole, args in sites("Refusal"):
        rid = args[0].value if args and isinstance(args[0], ast.Constant) else None
        rows.append((where, function, rid, text_of(args[1]) if len(args) > 1 else "", text_of(args[2]) if len(args) > 2 else ""))
    print(f"## 1. Refusals\n\n{len(rows)} places a Refusal is built (the pinned census counts them the same way; "
          f"{pinned()}).\n")
    print("| where | in | requirement | why it stops | what the Controller is told to do | rests on |\n|---|---|---|---|---|---|")
    for where, function, rid, message, action in rows:
        print(f"| {where} | {function} | {rid} | {cell(message)} | {cell(action)} | {rests_on([rid], reqs, bullets)} |")


def pinned() -> str:
    try:
        sys.path[:0] = [str(REPO / "tests" / "charter"), str(REPO / "tests" / "support")]
        from test_census import _refusal_sites  # needs pytest, which the project's venv has
        return f"the pinned test's own count is {len(_refusal_sites())}"
    except Exception as error:  # noqa: BLE001 -- a different interpreter may lack pytest: said, not hidden
        return f"the pinned test could not be imported here ({error.__class__.__name__})"


def problems(reqs, bullets) -> None:
    rows = {}
    for where, function, whole, args in sites("Problem", also=("_problem",)):
        message = text_of(args[0]) if args else "<built at run time>"
        action = text_of(args[1]) if len(args) > 1 else "<built at run time>"
        rows[where] = (function, message, action, AN_ID.findall(whole))
    flagged = {w: r for w, r in rows.items() if A_PERSON.search(r[2])}
    dynamic = sum(1 for r in rows.values() if r[2] == "<built at run time>")
    print(f"\n## 2. Problems whose next action is a person's\n\n{len(rows)} places a Problem is built (or its words, "
          f"by the launcher's `_problem`); "
          f"{len(flagged)} have a next action that reads as a person's (heuristic: {A_PERSON.pattern[:60]}...); "
          f"{dynamic} have a next action built at run time, which no reading of the source can classify. "
          f"None of these is a Refusal: the Controller can carry on after them; the question is whether it must "
          f"stop and hand over first.\n")
    print("| where | in | what went wrong | next action | requirements named beside it | rests on |\n|---|---|---|---|---|---|")
    for where, (function, message, action, ids) in flagged.items():
        print(f"| {where} | {function} | {cell(message, 110)} | {cell(action, 200)} | {', '.join(dict.fromkeys(ids)) or '-'} "
              f"| {rests_on(ids, reqs, bullets)} |")
    print("\nNext action built at run time (read the code, not the words):\n\n| where | in | what went wrong |\n|---|---|---|")
    for where, (function, message, action, ids) in rows.items():
        if action == "<built at run time>" and where not in flagged:
            print(f"| {where} | {function} | {cell(message, 140)} |")


def shipped(reqs, bullets) -> None:
    rows = []
    for path in sorted((SRC / "shipped").rglob("*")):
        if not path.is_file() or path.suffix not in (".md", ".txt", ".toml"):
            continue
        lines = path.read_text().splitlines()
        for number, line in enumerate(lines, start=1):
            for sentence in re.split(r"(?<=[.!?])\s+", line):
                if A_STOP_AND_ASK.search(sentence) and len(sentence) > 15:
                    near = " ".join(lines[max(0, number - 4):number + 3])
                    rows.append((f"{path.relative_to(SRC)}:{number}", sentence, AN_ID.findall(near)))
    print(f"\n## 3. Shipped skill sentences that tell the Controller to stop, ask or hand over\n\n{len(rows)} sentences "
          f"(a pattern on the words; a person reads them). Requirements are those named within three lines.\n")
    print("| where | sentence | rests on |\n|---|---|---|")
    for where, sentence, ids in rows:
        print(f"| {where} | {cell(sentence, 220)} | {rests_on(ids, reqs, bullets)} |")


def main() -> None:
    reqs, bullets = requirements(), charter_guarantees()
    print("# Waiting on a person\n")
    print(f"Charter guarantee lines read: {len(bullets)}. Requirements read: {len(reqs)}.\n")
    refusals(reqs, bullets)
    problems(reqs, bullets)
    shipped(reqs, bullets)


if __name__ == "__main__":
    main()
