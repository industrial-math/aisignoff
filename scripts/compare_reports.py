#!/usr/bin/env python3
"""Compare two aisignoff report --json files for the same checkout."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

AXES = {"G": "AI-Generation", "H": "Human-Review", "A": "AI-Review", "F": "Findings"}
OPEN = {"F2", "F3"}


def lines(report):
    """Reported lines by path. A file-level declaration is one unit."""
    return {
        f["path"]: {n: tuple(p.get(axis) for axis in AXES.values())
                    for p in f.get("parts", [f]) for lo, hi in p.get("runs", [[1, 1]])
                    for n in range(lo, hi + 1)}
        for f in report["files"]
    }


def ranges(numbers):
    runs = []
    for number in numbers:
        if runs and number == runs[-1][1] + 1:
            runs[-1][1] = number
        else:
            runs.append([number, number])
    return ", ".join(str(lo) if lo == hi else f"{lo}-{hi}" for lo, hi in runs)


def known_live(report, keys):
    if "review_entries" in report:
        return {(e["file"], e["entry"]) for e in report["review_entries"] if e["covers_lines"]}
    # Older reports give winning sources only. Use the record inventory from the other report
    # to recover names containing spaces as well as the usual one-word paths.
    sources = {source for f in report["files"] for p in f.get("parts", [f])
               for source in p.get("source", "").split(" + ")}
    return {(file, n) for file, n in keys if f"{file} attestation [{n}]" in sources}


def compare(before, after):
    old, new = lines(before), lines(after)
    for path in sorted(old.keys() | new.keys()):
        a, b = old.get(path, {}), new.get(path, {})
        changes = defaultdict(list)
        for n in sorted(a.keys() | b.keys()):
            for axis, was, now in zip(AXES, a.get(n, (None,) * 4), b.get(n, (None,) * 4)):
                if was != now:
                    changes[axis, was, now].append(n)
        for (axis, was, now), numbers in changes.items():
            flag = ""
            if axis == "F" and (was in OPEN or now in OPEN):
                if now == "F0" and was in OPEN:
                    flag = f" (newly cleared {was})"
                elif was in OPEN and (now not in OPEN or now < was):
                    flag = f" (lost {was})"
                elif was not in OPEN:
                    flag = f" (newly open {now})"
            yield f"{path} {axis} {ranges(numbers)}: {was or '–'} -> {now or '–'}{flag}"

    entries = {(e["file"], e["entry"]): e for e in after.get("review_entries", ())}
    previously_live = known_live(before, entries)
    if "review_entries" not in after:
        yield "After report has no review inventory. Entry coverage changes cannot be checked."
    for file, n in sorted(entries):
        entry = entries[file, n]
        if not entry["covers_lines"] and (file, n) in previously_live:
            target = f" ({entry['path']})" if entry.get("path") else ""
            yield f"{file} entry {n}{target}: no longer covers any line"
    if "review_entries" not in before:
        uncertain = sum(not e["covers_lines"] and key not in previously_live for key, e in entries.items())
        if uncertain:
            yield ("Before report shows winning sources only. "
                   f"Previous coverage is unknown for {uncertain} other entries covering no lines afterward.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    try:
        before, after = (json.loads(p.read_text(encoding="utf-8")) for p in (args.before, args.after))
        changes = list(compare(before, after))
    except (OSError, ValueError, KeyError, TypeError) as e:
        parser.error(str(e))
    print("\n".join(changes) if changes else "No line or review coverage changes.")


if __name__ == "__main__":
    main()
