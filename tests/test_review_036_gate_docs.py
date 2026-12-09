"""The review of the 1.0 contract (0.35.3): the gate's model entries and its own errors, and option names."""
import pytest

from aisignoff.gate import GateError, merge, parse
from test_gate import CATCH_ALL
from test_review_018 import DECL, Repo, no_ci  # noqa: F401


def entry(tier, vendor=None, name="Claude Opus", version="6"):
    v = f'vendor = "{vendor}"\n' if vendor else ""
    return f'[[model]]\nname = "{name}"\n{v}version = "{version}"\ntier = {tier}\n'


def merged(org, repo):
    return merge(parse("version = 1\n" + org + CATCH_ALL, "org")[0], parse("version = 1\n" + repo, "repo")[0])


# ---------------------------------------------------------------- the repository's entry replaces the organisation's
@pytest.mark.parametrize("org_vendor,repo_vendor", [("Anthropic", "Anthropic"), ("Anthropic", None), (None, "Anthropic"),
                                                    (None, None)])
def test_repository_entry_replaces_the_organisations(org_vendor, repo_vendor):
    gate = merged(entry(3, org_vendor), entry(0, repo_vendor))
    assert [m.tiers[None] for m in gate.models] == [0]


def test_names_are_compared_as_everywhere_else():
    gate = merged(entry(3, "Anthropic"), entry(0, "anthropic", name="claude  OPUS"))
    assert [m.tiers[None] for m in gate.models] == [0]


def test_other_vendor_or_version_is_another_model():
    assert len(merged(entry(3, "Anthropic"), entry(0, "Other")).models) == 2
    assert len(merged(entry(3, "Anthropic"), entry(0, "Anthropic", version="6.1")).models) == 2


@pytest.mark.parametrize("second", [entry(1, "Anthropic"), entry(1), entry(1, name="claude opus")])
def test_one_file_names_a_model_once(second):
    with pytest.raises(GateError, match="twice"):
        parse("version = 1\n" + entry(2, "Anthropic") + second, "f")
    with pytest.raises(GateError, match="twice"):
        parse("version = 1\n" + entry(2) + second, "f")


def test_same_name_other_vendors_in_one_file_stay_allowed():
    assert len(parse("version = 1\n" + entry(2, "A") + entry(1, "B"), "f")[0].models) == 2


# ---------------------------------------------------------------- the gate file's own errors
@pytest.mark.parametrize("version", ["1.0", "true", '"1"', "0"])
def test_version_must_be_the_integer_one(version):
    with pytest.raises(GateError, match="'version = 1' .the integer. is required"):
        parse(f"version = {version}\n", "f")


@pytest.mark.parametrize("text", ["version = 2\n", "version = 2\nnew-key = 1\n"])
def test_a_higher_version_needs_a_newer_aisignoff(text):
    with pytest.raises(GateError, match="needs a newer aisignoff"):
        parse(text, "f")


def test_unknown_key_is_a_typo_or_newer():
    with pytest.raises(GateError, match="a typo, or a key of a newer aisignoff"):
        parse("version = 1\nfoo = 1\n", "f")


# ---------------------------------------------------------------- the command line
@pytest.fixture
def repo(tmp_path):
    r = Repo(tmp_path)
    r.write("a.py", ["a"])
    r.commit("add a\n\n" + DECL)
    return r


def test_option_prefixes_are_refused(repo):
    for args in (["lint", "--stri"], ["report", "--tr"], ["report", "--fil"], ["diff", "HEAD", "--gener", "G0"],
                 ["--roo", "."]):
        code, out = repo.cli(*args)
        assert code == 2, (args, out)
        assert "usage:" in out


def test_full_short_and_equals_forms_work(repo):
    assert repo.cli("lint", "--strict")[0] == 0
    assert repo.cli("diff", "HEAD", "-g", "G0", "-H", "H0", "-a", "A0")[0] == 0
    assert repo.cli("diff", "HEAD", "--generation=G0")[0] == 0
    assert repo.cli("badge", "--out=badges", "--weight=lines")[0] == 0
    assert repo.cli("report", "--tree", "--weight=lines", "--depth=1")[0] == 0


def test_report_html_json_needs_tree(repo):
    code, out = repo.cli("report", "--html", "r.html", "--json")
    assert code == 2 and "--tree" in out
    assert not (repo.d / "r.html").exists()
    assert repo.cli("report", "--html", "r.html", "--tree", "--json")[0] == 0
    assert repo.cli("report", "--html", "r2.html")[0] == 0


def test_report_weight_needs_tree(repo):
    code, out = repo.cli("report", "--weight", "lines")
    assert code == 2 and "--tree" in out
    assert repo.cli("report", "--tree", "--weight", "lines")[0] == 0
