"""Write the manifest of the conformance corpus, or check it.

    python scripts/corpus_manifest.py           # write tests/conformance/cases.sha256
    python scripts/corpus_manifest.py --check   # exit 1 if a case file differs from its line

The manifest has one line per case file of tests/conformance/cases/, sorted by name: its SHA-256 and its name, as
sha256sum writes them. It marks the state of the corpus that the 1.0 contract (section 3) binds: adding a case adds
a line, and changing the line of an existing case is a change of the baseline, which needs a fix under section 3
with a Levels entry in the changelog, or 2.0. tests/test_conformance.py runs the check, so CI fails while a case
file and its line disagree."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "tests" / "conformance" / "cases"
MANIFEST = ROOT / "tests" / "conformance" / "cases.sha256"
RULE = ("adding a case adds a line; changing the line of an existing case changes the baseline of the 1.0 contract "
        "(section 3): a fix under its three conditions, listed under Levels in the changelog, or 2.0")


def current() -> str:
    """The manifest as the case files are now."""
    return "".join(f"{hashlib.sha256(case.read_bytes()).hexdigest()}  {case.name}\n"
                   for case in sorted(CASES.glob("*.toml")))


def problems() -> list[str]:
    """What differs between the manifest and the case files: a case whose hash differs, a case without a line, a
    line without a case."""
    def read(text: str) -> dict[str, str]:
        out = {}
        for line in text.splitlines():
            digest, _, name = line.partition("  ")
            out[name] = digest
        return out
    try:
        listed = read(MANIFEST.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [f"{MANIFEST.relative_to(ROOT)} is missing"]
    found = read(current())
    out = []
    for name in sorted(set(listed) | set(found)):
        if name not in found:
            out.append(f"{name}: the manifest lists it, but there is no such case")
        elif name not in listed:
            out.append(f"{name}: the case has no line in the manifest")
        elif listed[name] != found[name]:
            out.append(f"{name}: the case file differs from its line in the manifest")
    return out


def main(argv: list[str]) -> int:
    if argv == ["--check"]:
        found = problems()
        for p in found:
            print(p, file=sys.stderr)
        if found:
            print(f"{RULE}. Write the manifest with: python scripts/corpus_manifest.py", file=sys.stderr)
        return 1 if found else 0
    if argv:
        print(__doc__, file=sys.stderr)
        return 2
    MANIFEST.write_text(current(), encoding="utf-8")
    print(f"wrote {MANIFEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
