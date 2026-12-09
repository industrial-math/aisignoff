"""The findings of the independent review of 0.33.0."""
import json

import pytest

from aisignoff.config import ConfigError, load
from test_review_018 import Repo, no_ci  # noqa: F401

TOML = ('version = 4\n[[annotations]]\npath = "**"\nAI-Generation = "G0"\nHuman-Review = "H0"\n'
        'Reviewed-by = "Jane"\n[history]\nenabled = true\n')
D0 = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\nAI-Review: A0\n"
A2 = ('AI-Review = "A2"\nAI-Reviewed-by = "GPT Sol 6 (OpenAI), reviews/r.md"\nAI-Review-Findings = "major"')


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("AISIGNOFF_NO_CACHE", "1")
    (tmp_path / "r").mkdir()
    r = Repo(tmp_path / "r", TOML)
    r.write("a.py", ["a"])
    r.sha = r.commit("init\n\n" + D0)
    return r


def desc(tmp_path, text=D0):
    d = tmp_path / "d.md"
    d.write_text(text)
    return str(d)


def test_a_reset_record_may_be_deleted_also_after_the_review_folder_moved(repo, tmp_path):
    repo.write("reviews/r.md", ["report"])
    repo.write("reviews/r1.toml", [f'[[attestations]]\ncommit = "{repo.sha}"\n' + A2])
    recorded = repo.commit("review\n\n" + D0)
    repo.g("mv", "reviews", "rev2")
    (repo.d / "SIGNOFF.toml").write_text(TOML + '[review]\ndir = "rev2"\n')
    repo.commit("move the review folder\n\n" + D0)
    (repo.d / "SIGNOFF.toml").write_text(TOML + f'ai-reviews-since = "{recorded}"\n[review]\ndir = "rev2"\n')
    repo.commit("start fresh\n\n" + D0)
    repo.g("switch", "-qc", "drop")
    (repo.d / "rev2/r1.toml").unlink()
    repo.commit("drop the reset record")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path), "--base", "main")
    assert code == 0, out


@pytest.mark.parametrize("key", ["ai-reviews-since", "require-trailers-since"])
@pytest.mark.parametrize("value", ["main", "HEAD", "v1.0", "abc12"])
def test_the_since_settings_take_a_commit_hash_only(tmp_path, key, value):
    (tmp_path / "SIGNOFF.toml").write_text(TOML + f'{key} = "{value}"\n')
    # a full hash since 0.36: an abbreviation ("abc12") is named as one
    with pytest.raises(ConfigError, match="is abbreviated" if value == "abc12" else "full hash of a commit"):
        load(tmp_path)


def test_a_commit_before_the_reset_without_an_ai_review_is_a0(repo):
    repo.write("f.py", ["x"])
    sha = repo.commit("f\n\nAI-Generation: G0\nHuman-Review: H0\nReviewed-by: Jane\n")
    assert repo.cli("lint")[0] == 0  # 0.37.0: a message that declares both axes has the AI review A0
    (repo.d / "SIGNOFF.toml").write_text(TOML + f'ai-reviews-since = "{sha}"\n')
    repo.commit("start fresh\n\n" + D0)
    code, out = repo.cli("lint")
    assert code == 0, out


def test_a_branch_commit_with_lines_and_boxes_counts_with_the_highest_generation(repo, tmp_path):
    repo.g("switch", "-qc", "pr")
    repo.write("f.py", ["x"])
    repo.commit("f\n\nAI-Generation: G1\nAssisted-by: M\n\n- [x] **G3** AI-autonomous\n")
    code, out = repo.cli("lint", "--declare-from", desc(tmp_path, D0.replace("G0", "G1\nAssisted-by: M")),
                         "--base", "main")
    assert code == 1 and "says G3, above the G1" in out


def test_diff_json_says_its_mode(repo):
    repo.write("f.py", ["x"])
    code, out = repo.cli("diff", "main", "--json")
    assert code == 0, out
    assert json.loads(out)["mode"] == "history"


def test_badge_commits_counts_a_message_with_both_forms_as_unknown(repo, tmp_path):
    repo.write("f.py", ["x"])
    repo.commit("f\n\nAI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nAI-Review: A0\n\n- [x] **G0** human\n"
                "- [x] **H1** ran\n")
    assert repo.cli("lint")[0] == 1
    code, out = repo.cli("badge", "--commits", "--out", str(tmp_path / "b"))
    assert code == 0, out
    # 0.36: unknown on the axes the two forms give differently (the human review: Jane, and the author Dev), as lint
    # reads them; the generation they give alike counts
    assert "unknown" in json.loads((tmp_path / "b" / "ai-human-review.json").read_text())["message"]
    assert "unknown" not in json.loads((tmp_path / "b" / "ai-generation.json").read_text())["message"]
