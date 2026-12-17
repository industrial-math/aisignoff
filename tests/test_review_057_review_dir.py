"""Every spelling of the project root is refused as the review folder (0.57.0): "./././" read as "no folder", which
turned the AI reviews off without a word. Only "" disables the folder."""
import pytest

from aisignoff.config import ConfigError, load_text
from aisignoff.history import HistoryError
from aisignoff.review_history import _parse_folder
from test_review_018 import DECL, HIST, no_ci  # noqa: F401
from test_split_checks import CONFIG, check, proposal


def setting(value):
    return HIST + f'[review]\ndir = "{value}"\n'


@pytest.mark.parametrize("value", [".", "./", "././", "./././", ".//.", ".//./"])
def test_the_project_root_is_no_review_folder(tmp_path, value):
    with pytest.raises(ConfigError, match="project root"):
        load_text(setting(value), tmp_path / CONFIG)
    with pytest.raises(HistoryError, match="abc.*project root.*ai-reviews-since"):
        _parse_folder(setting(value), "abc")


@pytest.mark.parametrize("value,folder", [("", ""), ("docs/./reviews/", "docs/reviews"), ("./reviews", "reviews"),
                                          (".github/reviews", ".github/reviews"), ("...", "...")])
def test_other_spellings_keep_their_folder(tmp_path, value, folder):
    assert load_text(setting(value), tmp_path / CONFIG).review_dir == folder
    assert _parse_folder(setting(value), "abc") == folder


def test_a_proposal_cannot_disable_the_folder_this_way(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write(CONFIG, [setting("./././")])
    r.commit("a root-like folder")
    check(r, (2, 1))


def test_a_landed_value_is_named_and_can_be_reset(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write(CONFIG, [setting("./././")])
    bad = r.commit("landed under an earlier release\n\n" + DECL)
    code, out = r.cli("lint")
    assert code == 2 and "project root" in out, out
    r.write(CONFIG, [HIST])
    good = r.commit("correct it\n\n" + DECL)
    r.write("reviews/r.md", ["report"])
    r.write("reviews/r.toml", ["[[attestations]]", f'commit = "{good}"', 'AI-Review = "A1"', 'AI-Reviewed-by = "X"',
                               'AI-Review-Findings = "none"'])
    r.commit("a review\n\n" + DECL)
    code, out = r.cli("lint")
    assert code == 2 and bad in out and "ai-reviews-since" in out, out
    r.write(CONFIG, [HIST.replace("enabled = true", f'enabled = true\nai-reviews-since = "{good}"')])
    r.commit("start fresh\n\n" + DECL)
    code, out = r.cli("lint")
    assert code == 0, out
