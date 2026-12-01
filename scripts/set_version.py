"""Set the version of aisignoff everywhere it is written, or check that every place agrees.

    python scripts/set_version.py 0.28.0    # write it into every place below
    python scripts/set_version.py --check   # exit 1 if a place disagrees with pyproject.toml

pyproject.toml is the source; the other places pin it for readers to copy: the citation, the lock file, the
example workflows and pre-commit configuration, and the docs. The changelog isn't written, since its entry
needs words: --check only requires its first section to be the version. tests/test_versions.py runs the
check, so CI fails when a place is forgotten."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V = r"\d+\.\d+\.\d+(?:rc\d+)?"

# (files, pattern with the version as the group "v"): every match in every file must be the version
PLACES = [
    (["pyproject.toml"], rf'(?m)^version = "(?P<v>{V})"'),
    (["CITATION.cff"], rf'(?m)^version: "(?P<v>{V})"'),
    (["uv.lock"], rf'name = "aisignoff"\nversion = "(?P<v>{V})"'),
    (["examples/workflows/*.yml"], rf'AISIGNOFF_VERSION: "(?P<v>{V})"'),
    # the docs that show a workflow or a hook to copy; other pages name old versions on purpose
    (["examples/pre-commit-config.yaml", "docs/ci.md"], rf"\brev: v(?P<v>{V})"),
    (["examples/pre-commit-config.yaml", "docs/ci.md", "docs/cache.md", "examples/workflows/*.yml"],
     rf"aisignoff==(?P<v>{V})"),
    (["docs/compatibility.md"], rf"aisignoff is at (?P<v>{V})\."),
]
CHANGELOG = "docs/changelog.md"


def files(patterns: list[str]) -> list[Path]:
    out = []
    for p in patterns:
        out += sorted(ROOT.glob(p))
    return [f for f in out if f.name != "changelog.md"]  # the changelog names old versions on purpose


def current() -> str:
    m = re.search(PLACES[0][1], (ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    if not m:
        raise SystemExit("pyproject.toml has no version")
    return m.group("v")


def problems(version: str) -> list[str]:
    out = []
    for patterns, pattern in PLACES:
        found = False
        for f in files(patterns):
            for m in re.finditer(pattern, f.read_text(encoding="utf-8")):
                found = True
                if m.group("v") != version:
                    out.append(f"{f.relative_to(ROOT)}: {m.group(0)!r} isn't {version}")
        if not found:
            out.append(f"no version found in {', '.join(patterns)} ({pattern})")
    first = re.search(r"(?m)^## (\S+)", (ROOT / CHANGELOG).read_text(encoding="utf-8"))
    if not first or first.group(1) != version:
        out.append(f"{CHANGELOG}: the first section is {first.group(1) if first else 'missing'}, not {version}: "
                   "write its entry")
    return out


def write(version: str) -> list[str]:
    changed = []
    for patterns, pattern in PLACES:
        for f in files(patterns):
            text = f.read_text(encoding="utf-8")
            new = re.sub(pattern, lambda m: m.group(0)[:m.start("v") - m.start()] + version
                         + m.group(0)[m.end("v") - m.start():], text)
            if new != text:
                f.write_text(new, encoding="utf-8")
                changed.append(str(f.relative_to(ROOT)))
    return sorted(set(changed))


def main(argv: list[str]) -> int:
    if argv == ["--check"]:
        found = problems(current())
        for p in found:
            print(p, file=sys.stderr)
        return 1 if found else 0
    if len(argv) != 1 or not re.fullmatch(V, argv[0]):
        print(__doc__, file=sys.stderr)
        return 2
    for f in write(argv[0]):
        print(f"wrote {f}")
    for p in problems(argv[0]):
        print(f"still to do: {p}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
