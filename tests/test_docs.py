"""Check that published command examples and references remain usable."""

from pathlib import Path
import subprocess
import sys


def test_documentation_consistency():
    script = Path(__file__).resolve().parents[1] / "scripts" / "check_docs.py"
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_checker_reports_bad_examples_and_references(tmp_path):
    import runpy

    script = Path(__file__).resolve().parents[1] / "scripts" / "check_docs.py"
    check = runpy.run_path(str(script))["check"]
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "changelog.md").write_text("## 0.71.1\n\n- **Breaking:** an example\n", encoding="utf-8")
    (docs / "migrating.md").write_text("## To 0.71\n", encoding="utf-8")
    (docs / "index.md").write_text(
        '## A heading\n\n[Good](#a-heading) [Missing](#different)\n\n'
        '```sh\n$ aisignoff report --json \\\n  --tree --depth 2 > report.json 2> error.log\n'
        'env AISIGNOFF_NO_CACHE=1 aisignoff lint > /dev/null --nonexistent\n'
        'python3 -m aisignoff report --depth invalid\n```\n', encoding="utf-8")
    issues = check(tmp_path)
    assert len(issues) == 4, issues
    assert any("--nonexistent" in problem for problem in issues)
    assert any("--depth" in problem for problem in issues)
    assert any("#different" in problem for problem in issues)
    assert any("To 0.71.1" in problem for problem in issues)



def test_checker_reports_list_items_folded_into_a_paragraph(tmp_path):
    """The site's Markdown folds a list item right below a paragraph line into the paragraph (T73: contract 2.2)."""
    import runpy

    script = Path(__file__).resolve().parents[1] / "scripts" / "check_docs.py"
    checker = runpy.run_path(str(script))
    page = tmp_path / "page.md"
    page.write_text(
        "1. First item.\n"            # 1
        "\n"
        "    More of the first.\n"    # 3
        "2. Folded into it.\n"        # 4: reported
        "3. Same list, once.\n"
        "\n"
        "Text.\n"                     # 7
        "- Folded too.\n"             # 8: reported
        "\n"
        "## Heading\n"
        "- A list below a heading.\n"
        "\n"
        "- An item\n"
        "  wrapped on.\n"
        "- The next item.\n"
        "    - A nested one.\n"
        "\n"
        "```text\n"
        "Code.\n"
        "- in a fence\n"
        "```\n", encoding="utf-8")
    assert list(checker["folded_list_items"](list(checker["markdown"](page)))) == [4, 8]

# ---------------------------------------------------------------- links into the published site
SITE = "https://www.industrial-mathematics.org/aisignoff/"
PUBLISHED = {"signoff/"}  # the folder report of the repository itself, which the Docs workflow publishes


def site_links(root):
    """Every link into the site from what the package, its metadata and its examples ship: (file, page, anchor)."""
    import re

    pattern = re.compile(re.escape(SITE) + r"([A-Za-z0-9_./-]*)(?:#([A-Za-z0-9_-]+))?")
    sources = [root / "pyproject.toml", root / "CITATION.cff", root / "README.md"]
    sources += [p for folder in ("src/aisignoff", "examples") for p in sorted((root / folder).rglob("*"))
                if p.is_file() and p.suffix in {".py", ".md", ".html", ".yml", ".yaml", ".toml"}]
    for path in sources:
        for match in pattern.finditer(path.read_text(encoding="utf-8")):
            yield path.relative_to(root), match[1], match[2]


def test_links_into_the_site_name_a_page_and_heading_that_exist():
    """URLs that code, templates and reports print (SPEC_URL, RETIRED_URL, the footer of report.html) must keep
    working when pages are reorganised: each names a page of docs/ and, if it has one, a heading there."""
    import runpy

    root = Path(__file__).resolve().parents[1]
    checker = runpy.run_path(str(root / "scripts" / "check_docs.py"))
    found = list(site_links(root))
    assert {page for _, page, _ in found} >= {"levels/", "migrating-0x/", ""}, found
    for source, page, anchor in found:
        if page in PUBLISHED:
            continue
        doc = root / "docs" / (page.rstrip("/") + ".md" if page else "index.md")
        assert page in ("",) or page.endswith("/"), (source, page)
        assert doc.exists(), f"{source}: {SITE}{page} has no page {doc.relative_to(root)}"
        if anchor:
            ids = checker["heading_ids"](list(checker["markdown"](doc)))
            assert anchor in ids, f"{source}: {SITE}{page}#{anchor} has no heading in {doc.relative_to(root)}"


def test_the_retired_options_point_at_the_section_that_explains_them():
    from aisignoff.cli import RETIRED_URL

    assert RETIRED_URL == SITE + "migrating-0x/#to-061"
