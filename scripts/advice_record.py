"""Prints the record block of the starting advice, `RECOMMENDATIONS.md`, or refuses (DECIDE-2; ROU-221).

The founder's decision, 2026-12-09: the advice's own evidence is "your two Macs' records, said with their
counts", read again and dated at each release.

    .venv/bin/python scripts/advice_record.py --day YYYY-MM-DD --release X.Y.Z FIRST.json SECOND.json

Each document is what `routemark report --json` printed on one machine. The documents hold project paths and stay
outside the repository: they are never committed. Only a document's `track_record` is read: the rows of each
harness, provider and model, added across the documents and across effort levels. A row is printed where its
tasks reach the documents' own `too_few_under`; the rest are counted in one sentence. Rows are in alphabetical
order, never by a count. No project's path or name is read or printed. It prints the block and nothing else; it
exits non-zero with one plain sentence when a document does not parse, has no track record, or the documents
disagree on `too_few_under`.
"""
import argparse
import json
import re
import sys

from routemark import credentials

# The record line's fixed shape: `scripts/build_and_verify_package.py` reads it.
# A release as `pyproject.toml` writes it, pre-releases included; the build reads the record line with the same.
RELEASE = re.compile(r"[0-9A-Za-z][0-9A-Za-z.+!-]*")
RECORD_LINE = re.compile(r"^Record read on (\d{4}-\d{2}-\d{2}) for release (" + RELEASE.pattern + r")\.$", re.M)
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
# A harness, provider or model as Routemark records them: a plain name on one line, never a path, nothing that
# would break a markdown table's cell or be read as markdown, and nothing the credential remover would change.
NAME = re.compile(r"[A-Za-z0-9~][A-Za-z0-9._:/~+-]{0,99}")
A_PATH = re.compile(r"(^|/)(Users|home|private|tmp|var)/|^~/")
COUNTED = ("tasks", "merged")


class Refused(Exception):
    """Nothing was printed, and the words say why."""


def _count(row, fact, where):
    value = row.get(fact)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise Refused(f"{where} has a row whose {fact} is not a count, so nothing was printed.")
    return value


def _name(row, fact, where):
    value = row.get(fact)
    if (not isinstance(value, str) or not NAME.fullmatch(value) or A_PATH.search(value)
            or credentials.redact(value) != value):
        raise Refused(f"{where} has a row whose {fact} is not a plain name, so nothing was printed.")
    return value


def _track_record(path):
    where = f"The document {path}"
    try:
        with open(path, encoding="utf-8") as handle:
            document = json.load(handle)
    except (OSError, UnicodeDecodeError) as error:
        raise Refused(f"{where} could not be read ({error.__class__.__name__}), so nothing was printed.")
    except json.JSONDecodeError:
        raise Refused(f"{where} does not parse as JSON, so nothing was printed.")
    record = document.get("track_record") if isinstance(document, dict) else None
    if record is None:
        raise Refused(f"{where} has no track_record: it is not what `routemark report --json` prints, so "
                      "nothing was printed.")
    rows = record.get("by_delegate") if isinstance(record, dict) else None
    left_out = record.get("left_out") if isinstance(record, dict) else None
    under = record.get("too_few_under") if isinstance(record, dict) else None
    if (not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows)
            or not isinstance(left_out, dict) or isinstance(under, bool) or not isinstance(under, int)):
        raise Refused(f"{where} has a track_record that is not the shape `routemark report --json` prints, so "
                      "nothing was printed.")
    return rows, _count(left_out, "changed_partway", where), under


def block(paths, day, release):
    if not DAY.fullmatch(day):
        raise Refused(f"The day {day!r} is not of the shape YYYY-MM-DD, so nothing was printed.")
    if not RELEASE.fullmatch(release):
        raise Refused(f"The release {release!r} is not of the shape of a release, so nothing was printed.")
    added, changed_partway, unders = {}, 0, []
    for path in paths:
        rows, changed, under = _track_record(path)
        unders.append(under)
        changed_partway += changed
        where = f"The document {path}"
        for row in rows:
            key = tuple(_name(row, fact, where) for fact in ("harness", "provider", "model"))
            figures = added.setdefault(key, dict.fromkeys(COUNTED, 0))
            for fact in COUNTED:
                figures[fact] += _count(row, fact, where)
    if len(set(unders)) > 1:
        raise Refused("The documents disagree on how few tasks are too few to compare ("
                      + " and ".join(str(u) for u in sorted(set(unders))) + "), so nothing was printed.")
    under = unders[0]
    shown = sorted(key for key, figures in added.items() if figures["tasks"] >= under)
    rest = [figures for key, figures in added.items() if figures["tasks"] < under]
    lines = [f"Record read on {day} for release {release}.", "",
             "| Harness | Provider | Model | Tasks | Merged |", "|---|---|---|---|---|"]
    for key in shown:
        harness, provider, model = key
        lines.append(f"| {harness} | {provider} | {model} | "
                     + " | ".join(str(added[key][fact]) for fact in COUNTED) + " |")
    held = sum(figures["tasks"] for figures in rest)
    lines += ["", f"Not in the table: {len(rest)} more {_plural(len(rest), 'combination')} with fewer than "
                  f"{under} tasks each, {held} {_plural(held, 'task')} between them, and {changed_partway} "
                  f"{_plural(changed_partway, 'task')} that changed harness, provider, model or effort level "
                  f"partway and {'is' if changed_partway == 1 else 'are'} in no row."]
    return "\n".join(lines) + "\n"


def _plural(n, word):
    return word if n == 1 else word + "s"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--day", required=True, help="the day the record was read, YYYY-MM-DD")
    parser.add_argument("--release", required=True, help="the release it was read for, as pyproject.toml writes it")
    parser.add_argument("documents", nargs="+", help="what `routemark report --json` printed on each machine")
    args = parser.parse_args(argv)
    try:
        sys.stdout.write(block(args.documents, args.day, args.release))
    except Refused as refused:
        print(refused, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
