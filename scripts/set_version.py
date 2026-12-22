"""Set the version of aisignoff everywhere it is written, or check that every place agrees.

    python scripts/set_version.py 0.28.0    # write it into every place below
    python scripts/set_version.py --check   # exit 1 if a place disagrees with pyproject.toml

pyproject.toml is the source; the other places pin it for readers to copy: the citation, the lock file, the
example workflows and pre-commit configuration, and the docs. The changelog isn't written, since its entry
needs words: --check only requires its first released section to be the version. A section above it may be
marked "(unreleased)", the entry of the next release while it is written. The changelog of 0.x is an archive
page; while docs/changelog.md has no released section yet, the first one there counts. tests/test_versions.py
runs the check, so CI fails when a place is forgotten."""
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
    (["docs/compatibility.md"], rf"AIsignoff is at (?P<v>{V})\."),
]
CHANGELOG = "docs/changelog.md"
ARCHIVE = "docs/changelog-0x.md"  # the changelog of 0.x
RELEASED = re.compile(rf"(?m)^## ({V})(?! \(unreleased\))\b")


def files(patterns: list[str]) -> list[Path]:
    out = []
    for p in patterns:
        out += sorted(ROOT.glob(p))
    return [f for f in out if not f.name.startswith("changelog")]  # the changelogs name old versions on purpose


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
    first = released()
    if first != version:
        out.append(f"{CHANGELOG}: the first released section is {first or 'missing'}, not {version}: "
                   "write its entry")
    return out


def released() -> str | None:
    """The version of the first released section of the changelog, else of the archive of 0.x."""
    for name in (CHANGELOG, ARCHIVE):
        path = ROOT / name
        if path.exists() and (m := RELEASED.search(path.read_text(encoding="utf-8"))):
            return m.group(1)
    return None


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
