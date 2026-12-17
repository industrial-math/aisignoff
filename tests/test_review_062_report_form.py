"""What a new AI-Review-Report may be (0.62.0, contract 6.7): a link names a host, and a path is the one git tracks.
attest --report refuses the same spellings before it writes them. Landed records keep their reading."""
import pytest

from test_review_018 import DECL, no_ci  # noqa: F401
from test_review_059_report_key import OTHER, judge, record
from test_split_checks import GATE, STRICT, proposal

NO_LINKS = ["https://?draft", "https://#details", "https://:443/review", "https://:443", "https:///review",
            "https://user@/review", "https://example.org:99999/r", "https://example.org:port/r", "https://[::1/r",
            "https://./r", "ftp://example.org/r", "see https://example.org/r"]
LINKS = ["https://example.org", "HTTPS://Example.org:8443/a?b#c", "http://localhost:3000/r", "http://[::1]:80/r",
         "https://bücher.example/r", "https://my_host/r", "https://user@example.org/r"]
SPELLINGS = ["reviews/new.md/", "./reviews/new.md", "reviews//new.md", "reviews/missing/../new.md",
             "reviews/./new.md", "../project/reviews/new.md"]


@pytest.fixture
def r(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{GATE: STRICT.replace('"A1"', '"A2"')})
    r.write("src/solver.py", ["edited"])
    r.write("reviews/new.md", ["the report"])
    r.commit("edit")
    return r


def attest(r, report):
    code, out = r.cli("attest", "--self", "-a", "A2", "--findings", "none", "--to", "reviews/pr.toml",
                      "--ai-reviewed-by", OTHER, "--report", str(report))
    assert (code == 0) is (r.d / "reviews/pr.toml").exists()
    return code, out


@pytest.mark.parametrize("report", NO_LINKS)
def test_a_link_without_a_host_is_no_report(r, report):
    code, out = attest(r, report)
    assert code == 2 and "isn't a link" in out, out
    code, out = judge(r, OTHER, report)
    assert code == 1 and "isn't a link" in out, out


@pytest.mark.parametrize("report", LINKS)
def test_a_link_is_read_for_its_syntax_only(r, report):
    assert judge(r, OTHER, report)[0] == 0
    assert attest(r, report)[0] == 0


@pytest.mark.parametrize("report", SPELLINGS)
def test_a_path_has_one_spelling(r, report):
    code, out = attest(r, report)
    assert code == 2 and "give it as reviews/new.md" in out, out
    code, out = judge(r, OTHER, report)
    # the check reads a checkout of its own, so the folder of this one is no part of the project
    assert code == 1 and ("give it as reviews/new.md" in out or "outside the project" in out), out


def test_an_absolute_path_is_refused_with_the_relative_one(r, tmp_path):
    code, out = attest(r, r.d / "reviews/new.md")
    assert code == 2 and "give it as reviews/new.md" in out, out
    code, out = attest(r, tmp_path / "elsewhere.md")
    assert code == 2 and "outside the project" in out, out
    assert attest(r, "reviews/new.md")[0] == 0


def test_a_project_in_a_subfolder_names_the_report_from_its_own_root(r):
    r.g("switch", "-q", "main")
    for name in ("SIGNOFF.toml", "f.py", ".github"):
        (r.d / "sub").mkdir(exist_ok=True)
        r.g("mv", name, f"sub/{name}")
    r.commit("into a subfolder\n\n" + DECL)
    r.g("switch", "-qC", "topic")
    r.write("sub/src/solver.py", ["edited"])
    r.write("sub/reviews/new.md", ["the report"])
    r.write("elsewhere.md", ["no file of the project"])
    r.commit("edit")
    args = ("--root", "sub", "attest", "--self", "-a", "A2", "--findings", "none", "--ai-reviewed-by", OTHER,
            "--to", "sub/reviews/pr.toml", "--report")
    for report in ("../elsewhere.md", "sub/../../elsewhere.md"):
        code, out = r.cli(*args, report)
        assert code == 2 and "outside the project" in out, out
    code, out = r.cli(*args, "reviews/new.md")
    assert code == 0, out
    r.commit("review")
    (r.d.parent / "description").write_text(DECL)
    code, out = r.cli("--root", "sub", "check-pr", "--base", "main", "--landing-branch", "main", "--topic", "topic",
                      "--declare-from", str(r.d.parent / "description"), "--author", "Dev")
    assert code == 0, out


@pytest.mark.parametrize("report", ["https://?draft", "reviews/new.md/", "/srv/reviews/new.md"])
def test_a_landed_record_keeps_its_reading(r, report):
    record(r, OTHER, report)
    r.g("switch", "-q", "main")
    r.g("merge", "-q", "--no-ff", "-m", "landed\n\n" + DECL, "topic")
    code, out = r.cli("lint", "--landed", "--strict")
    assert code == 0, out
    assert '"AI-Review": "A2"' in r.cli("report", "--json")[1]
    r.g("switch", "-qc", "next")
    r.write("g.py", ["new"])
    r.commit("next")
    code, out = r.cli("lint")
    assert code == 0, out
