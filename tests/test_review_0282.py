"""The findings of the independent review of the whole codebase at 0.28.2 (reviews/2026-12-01-v0.28.2-astra.md):
a marker in a fenced example, an annotation's pattern, a network error read as a 404, a repository without
SIGNOFF.toml, a root-only rule and the description, the most specific template box, a file name read as a pattern,
diff and override, the commit badge and the hard rules, a credential in a message, an invalid level, a file named
constructor in the HTML report, and a weaker new review next to a stronger old one."""
import json
import os
import stat

import pytest

from aisignoff import guide, prbody
from aisignoff.gate import GateError, check, merge, parse
from test_gate import CATCH_ALL, RANKING, decl, rules  # noqa: F401
from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401
from test_review_0252 import levels  # noqa: F401

GATE = RANKING + CATCH_ALL
G0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Dev\nAI-Review: A0\n"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    d = tmp_path / "repo"
    d.mkdir()
    return Repo(d)


def text(tmp_path, body):
    p = tmp_path / "d.md"
    p.write_text(body)
    return str(p)


# ---------------------------------------------------------------- 1. a marker in a fenced example
def test_a_marker_in_a_fenced_example_keeps_the_projects_text(tmp_path):
    path = tmp_path / "AGENTS.md"
    guide.add_pointer(path, create=True)
    path.write_text("# Ours\n\n```markdown\n<!-- aisignoff:begin -->\n```\n\nKeep these.\n\n" + path.read_text())
    guide.add_pointer(path, create=True)
    guide.add_pointer(path, create=True)
    assert "Keep these." in path.read_text() and path.read_text().count("<!-- aisignoff:end -->") == 1


# ---------------------------------------------------------------- 2. an annotation is checked by the files it covers
def test_an_annotation_is_checked_by_the_files_it_covers(repo, tmp_path):
    repo.write(".github/aisignoff-gate.toml", [GATE + '\n[[review]]\npath = "docs/a"\nmin-human = "H2"\n'])
    repo.write("docs/a", ["x"])
    repo.commit("base\n\n" + DECL)
    repo.g("switch", "-qc", "feature")
    with open(repo.d / "SIGNOFF.toml", "a") as fh:
        fh.write('\n[[annotations]]\npath = "docs/**"\nAI-Generation = "G0"\nHuman-Review = "H1"\n'
                 'Reviewed-by = ["Dev"]\n')
    repo.commit("annotate")
    code, out = repo.cli("lint", "--declare-from", text(tmp_path, G0), "--base", "main")
    assert code == 1 and "(docs/a): the gate needs at least H2" in out


# ---------------------------------------------------------------- 3. a network error isn't a 404
def test_a_network_error_with_404_in_the_host_isnt_a_missing_file(tmp_path, monkeypatch):
    stub = tmp_path / "bin" / "gh"
    stub.parent.mkdir()
    stub.write_text("#!/bin/sh\necho 'error connecting to git404.example.invalid' >&2\nexit 1\n")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{stub.parent}{os.pathsep}{os.environ['PATH']}")
    with pytest.raises(prbody.Unreachable):
        prbody.fetch_github("git404.example.invalid", "lab/.github", "aisignoff/gate.toml", True)


# ---------------------------------------------------------------- 4. without SIGNOFF.toml
def test_without_signoff_toml_the_base_must_resolve_and_no_gate_applies(repo, tmp_path):
    (repo.d / "SIGNOFF.toml").unlink()
    repo.write(".github/aisignoff-gate.toml", [GATE + '\n[[review]]\npath = "docs/**"\nmin-human = "H2"\n'])
    repo.commit("no signoff")
    repo.g("switch", "-qc", "feature")
    repo.write("docs/a", ["x"])
    repo.commit("change")
    assert repo.cli("lint", "--declare-from", text(tmp_path, G0), "--base", "no-such-branch")[0] == 2
    code, out = repo.cli("lint", "--declare-from", text(tmp_path, G0), "--base", "main")
    assert code == 0 and "the gate needs" not in out  # 0.31: without [history], no gate


# ---------------------------------------------------------------- 5. a root-only rule isn't the description's
def test_a_rule_for_the_files_of_the_root_isnt_the_descriptions():
    g = rules('\n[[review]]\npath = "*"\nmin-human = "H2"\n')
    assert check(g, None, decl(h="H1")) == []
    assert any("needs at least H2" in p for p in check(g, "top.py", decl(h="H1")))


# ---------------------------------------------------------------- 6. the most specific box
def test_pr_body_ticks_the_most_specific_box():
    template = ("- [ ] **G3** x\n- [ ] **Writer 6** (Lab) [effort=]\n- [ ] **Writer 6.2** (Lab) [effort=]\n"
                "- [ ] **H1** x\n")
    out, _ = prbody.with_models(template, ["Writer 6.2.1 (Lab)"], "high")
    assert "- [x] **Writer 6.2.1** (Lab) [effort=high]" in out  # the box of 6.2, with the version that wrote (0.35.1) and "- [ ] **Writer 6** (Lab)" in out


# ---------------------------------------------------------------- 7. a file name is never a pattern
def test_a_binary_named_like_a_pattern_keeps_its_own_owner(repo):
    (repo.d / "sample[1]").write_bytes(b"\0a")
    repo.commit("first\n\n" + G0)
    (repo.d / "sample1").write_bytes(b"\0b")
    repo.commit("second\n\nAI-Generation: G3\nAssisted-by: M\nHuman-Review: H1\nReviewed-by: Dev\nAI-Review: A0\n")
    assert levels(repo, "sample[1]")[0].startswith("G0") and levels(repo, "sample1")[0].startswith("G3")


# ---------------------------------------------------------------- 8. diff keeps an override
def test_diff_keeps_the_levels_of_an_override_file(repo, tmp_path):
    repo.write("SIGNOFF.toml", [HIST.replace('[history]\nenabled = true\ndefault-branch = "main"\n', "") +
                                '\n[[annotations]]\npath = "a.py"\nprecedence = "override"\nAI-Generation = "G0"\n'
                                'Human-Review = "H1"\nReviewed-by = ["Dev"]\n'])
    repo.write("a.py", ["one"])
    repo.commit("base\n\n" + DECL)
    repo.g("switch", "-qc", "feature")
    repo.write("a.py", ["one", "two"])
    repo.commit("edit")
    code, out = repo.cli("diff", "main", "--json", "--declare-from", text(tmp_path, DECL))
    assert code == 0, out
    assert json.loads(out)["total"]["levels_added"]["AI-Generation"] == {"G0": 1}


# ---------------------------------------------------------------- 9. the commit badge and the hard rules
def test_the_commit_badge_counts_a_review_without_its_human_as_unknown(repo, tmp_path):
    repo.write("a.txt", ["1"])
    repo.commit("x\n\nAI-Generation: G0\nHuman-Review: H3\nAI-Review: A0\n")  # no Reviewed-by
    code, out = repo.cli("badge", "--commits", "--out", str(tmp_path / "b"))
    assert code == 0, out
    assert "H3" not in json.loads((tmp_path / "b" / "ai-human-review.json").read_text())["message"]


# ---------------------------------------------------------------- 10, 11, 12
def test_a_message_shows_a_remote_without_its_credentials():
    assert prbody.shown_url("https://user:token@example.org/single") == "https://example.org/single"
    assert prbody.shown_url("git@github.com:o/r.git") == "git@github.com:o/r.git"


def test_a_level_that_isnt_a_string_is_a_configuration_error():
    with pytest.raises(GateError, match="'min-human' must be one of"):
        merge(None, parse(GATE + '\n[[review]]\npath = "x"\nmin-human = ["H1"]\n', "t")[0])


def test_the_report_looks_languages_up_by_own_keys_only():
    from importlib.resources import files
    html = files("aisignoff").joinpath("report.html").read_text(encoding="utf-8")
    assert "Object.prototype.hasOwnProperty.call(table, key)" in html


# ---------------------------------------------------------------- 19. every new review is checked
def test_a_weaker_new_review_next_to_a_stronger_old_one_is_checked(repo, tmp_path):
    repo.write(".github/aisignoff-gate.toml", [GATE + '\n[[review]]\npath = "**"\nmin-tier = { A1 = 2 }\n'])
    repo.write("a.py", ["x"])
    sha = repo.commit("code\n\n" + DECL)
    record = ('[[attestations]]\ncommit = "{sha}"\nAI-Review = "{a}"\nAI-Reviewed-by = ["{who}, reviews/{n}.md"]\n'
              'AI-Review-Findings = "{f}"')
    repo.write("reviews/one.md", ["r"])
    repo.write("reviews/one.toml", [record.format(sha=sha, a="A2", who="GPT Sol 6.2 (OpenAI) [effort=xhigh]", n="one",
                                                  f="none")])
    repo.commit("first review")
    repo.g("switch", "-qc", "review")
    repo.write("reviews/two.md", ["r"])
    repo.write("reviews/two.toml", [record.format(sha=sha, a="A1", who="Claude Sonnet 6 (Anthropic)", n="two",
                                                  f="major")])
    repo.commit("a weaker review")
    code, out = repo.pr_check("review", "", tmp_path)
    assert code == 1 and "the gate needs tier 2 for an A1 review" in out
