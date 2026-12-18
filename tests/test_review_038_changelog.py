"""0.38.0, the review of 0.37.0 for 1.0 (interface 8): every entry of a release in the changelog is marked with one of
the six sections of contract 1.4, as a bold lead-in that starts with the word."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- the changelog's sections (contract 1.4)
SECTIONS = ("Breaking", "Levels", "Deprecated", "Added", "Fixed", "Changed")
FIRST = (0, 38, 0)  # the first release whose entry has this form


def unmarked(text: str) -> list[str]:
    """The top-level entries of the releases from FIRST on that don't start with the bold name of a section."""
    out, version = [], None
    for line in text.splitlines():
        m = re.match(r"^## (\d+)\.(\d+)\.(\d+)\b", line)
        if m:
            version = tuple(int(x) for x in m.groups())
        elif line.startswith("## "):
            version = None
        elif version is not None and version >= FIRST and line.startswith(("- ", "* ")):
            if not re.match(rf"^[-*] \*\*(?:{'|'.join(SECTIONS)})\b", line):
                out.append(f"{'.'.join(map(str, version))}: {line[:80]}")
    return out


def test_the_checker_accepts_the_six_sections_and_nothing_else():
    text = ("# Changelog\n\n## 0.39.0\n\nIntro.\n\n- **Levels: a fix.** Text.\n- **Added:** `x`.\n  - a nested point\n"
            "- **Breaking (the gate): y.**\n- **New: z.**\n- **The contract:** w.\n- Plain.\n\n"
            "## 0.37.0\n\n- **New:** old entries keep their form.\n")
    assert unmarked(text) == ["0.39.0: - **New: z.**", "0.39.0: - **The contract:** w.", "0.39.0: - Plain."]
    assert unmarked("## 1.0.0\n\n- **Deprecated:** a.\n- **Fixed:** b.\n- **Changed:** c.\n") == []


def test_every_entry_of_the_changelog_names_its_section():
    # the changelog from 1.0.0 on, and the archive of 0.x
    found = [problem for name in ("changelog.md", "changelog-0x.md")
             for problem in unmarked((ROOT / "docs" / name).read_text(encoding="utf-8"))]
    assert not found, ("every entry of a release from 0.38.0 on starts with one of "
                       f"{', '.join(f'**{s}' for s in SECTIONS)} (contract 1.4):\n" + "\n".join(found))
