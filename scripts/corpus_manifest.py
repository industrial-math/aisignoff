"""Write the manifest of the conformance corpus, or check it.

    python scripts/corpus_manifest.py           # write tests/conformance/cases.sha256
    python scripts/corpus_manifest.py --check   # exit 1 if a case file differs from its line

The manifest has one line per case file of tests/conformance/cases/, sorted by name: the SHA-256 of what the case
asserts and builds, and its name, as sha256sum writes them. What is hashed is the case file read as TOML, without its
top-level keys "description" and "contract" (and without its comments, which TOML drops), written as JSON in UTF-8,
with the keys in the order of the file and without spaces (json.dumps with ensure_ascii=False and separators=(",",
":")): so a case's prose and the section it cites (a reference, which the coverage test checks) can be corrected
without a change of its line, while a change of a step, an expected level or an exit code changes it. A last line
gives the SHA-256 of tests/conformance/runner.py as a file, and the name runner.py: the runner says what the steps
and expectations of a case mean. It marks the state of the corpus that the 1.0 contract (section 3) binds: adding a case adds a line, and
changing or removing the line of an existing case is a change of the baseline, which needs a fix under section 3 with a Levels
entry in the changelog, or 2.0. tests/test_conformance.py runs the check, so CI fails while a case file and its line
disagree."""
from __future__ import annotations

import hashlib
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "tests" / "conformance" / "cases"
RUNNER = ROOT / "tests" / "conformance" / "runner.py"
MANIFEST = ROOT / "tests" / "conformance" / "cases.sha256"
RULE = ("adding a case adds a line; changing or removing the line of an existing case changes the baseline of the "
        "1.0 contract (section 3): a fix under its three conditions, listed under Levels in the changelog, or 2.0")


def digest(text: str) -> str:
    """The SHA-256 of what a case file asserts and builds: its TOML without "description" and "contract", as canonical
    JSON."""
    data = tomllib.loads(text)
    data.pop("description", None)
    data.pop("contract", None)
    canonical = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def current() -> str:
    """The manifest as the case files and the runner are now."""
    return "".join(f"{digest(case.read_text(encoding='utf-8'))}  {case.name}\n"
                   for case in sorted(CASES.glob("*.toml"))) + \
        f"{hashlib.sha256(RUNNER.read_bytes()).hexdigest()}  {RUNNER.name}\n"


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
        what = "the runner" if name == RUNNER.name else "the case file"
        if name not in found:
            out.append(f"{name}: the manifest lists it, but there is no such case")
        elif name not in listed:
            out.append(f"{name}: {what} has no line in the manifest")
        elif listed[name] != found[name]:
            out.append(f"{name}: {what} differs from its line in the manifest")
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
