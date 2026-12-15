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
