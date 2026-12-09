"""aisignoff pr-body: the pull request template GitHub would use, the repository's own or its owner's default."""
import json
import subprocess

import pytest

from aisignoff import prbody
from aisignoff.cli import main


@pytest.fixture(autouse=True)
def human_account(monkeypatch):
    """gh signed in as a person, whatever the machine running the tests has (a workflow's token is a bot)."""
    monkeypatch.setattr(prbody, "gh_account", lambda host="github.com": ("someone", False))


def git_repo(path, remote="https://github.com/acme/widgets.git"):
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    if remote:
        subprocess.run(["git", "-C", str(path), "remote", "add", "origin", remote], check=True)
    return path


class FakeGitHub:
    """The contents API of some repositories: {repo: {path: text}}; records what was asked."""

    def __init__(self, repos, down=False):
        self.repos, self.down, self.calls = repos, down, []

    def __call__(self, host, repo, path, raw):
        self.calls.append((host, repo, path, raw))
        if self.down:
            raise prbody.Unreachable("no network")
        files = self.repos.get(repo)
        if files is None:
            return None
        if raw:
            return files[path].encode() if path in files else None
        prefix = f"{path}/" if path else ""
        entries = {}
        for f in files:
            if f.startswith(prefix):
                head, _, rest = f[len(prefix):].partition("/")
                entries[head] = "dir" if rest else "file"
        if not entries:
            return None
        return json.dumps([{"name": n, "type": t} for n, t in entries.items()]).encode()


ORG = {"acme/.github": {".github/PULL_REQUEST_TEMPLATE.md": "org template\n", "README.md": "x"}}


def test_own_template_wins_over_the_owner(tmp_path):
    git_repo(tmp_path)
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github" / "pull_request_template.md").write_text("own\n", encoding="utf-8")
    gh = FakeGitHub(ORG)
    t, note = prbody.find(tmp_path, fetch=gh)
    assert t.text == "own\n" and t.source == ".github/pull_request_template.md"
    assert gh.calls == []


@pytest.mark.parametrize("path", ["PULL_REQUEST_TEMPLATE.md", "docs/Pull_Request_Template.md",
                                  ".github/pull_request_template.md"])
def test_own_template_any_location_and_case(tmp_path, path):
    git_repo(tmp_path)
    (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / path).write_text("own\n", encoding="utf-8")
    t, _ = prbody.find(tmp_path, offline=True)
    assert t.source == path


def test_github_folder_before_root_before_docs(tmp_path):
    git_repo(tmp_path)
    for d, text in (("docs", "docs"), ("", "root"), (".github", "dotgithub")):
        (tmp_path / d).mkdir(exist_ok=True)
        (tmp_path / d / "pull_request_template.md").write_text(text, encoding="utf-8")
    assert prbody.find(tmp_path, offline=True)[0].text == "dotgithub"


def test_found_from_a_subfolder(tmp_path):
    git_repo(tmp_path)
    (tmp_path / "pull_request_template.md").write_text("own", encoding="utf-8")
    (tmp_path / "pkg").mkdir()
    assert prbody.find(tmp_path / "pkg", offline=True)[0].text == "own"


def test_template_folder(tmp_path):
    git_repo(tmp_path)
    d = tmp_path / ".github" / "PULL_REQUEST_TEMPLATE"
    d.mkdir(parents=True)
    (d / "feature.md").write_text("feature", encoding="utf-8")
    assert prbody.find(tmp_path, offline=True)[0].text == "feature"  # the only one
    (d / "bugfix.md").write_text("bugfix", encoding="utf-8")
    with pytest.raises(prbody.PrBodyError, match="bugfix.md, feature.md. Pick one with --template"):
        prbody.find(tmp_path, offline=True)
    assert prbody.find(tmp_path, "bugfix", offline=True)[0].text == "bugfix"
    assert prbody.find(tmp_path, "Feature.md", offline=True)[0].text == "feature"
    with pytest.raises(prbody.PrBodyError, match="no pull request template 'docs'"):
        prbody.find(tmp_path, "docs", offline=True)


def test_owner_default_from_its_dot_github_repository(tmp_path):
    git_repo(tmp_path, "git@github.com:acme/widgets.git")
    gh = FakeGitHub(ORG)
    t, note = prbody.find(tmp_path, fetch=gh)
    assert t.text == "org template\n"
    assert note == "the default template of the owner, acme/.github: .github/PULL_REQUEST_TEMPLATE.md"
    assert {c[1] for c in gh.calls} == {"acme/.github"}
    assert gh.calls[-1] == ("github.com", "acme/.github", ".github/PULL_REQUEST_TEMPLATE.md", True)


def test_owner_default_in_docs_and_in_a_folder(tmp_path):
    git_repo(tmp_path)
    gh = FakeGitHub({"acme/.github": {"docs/pull_request_template.md": "docs"}})
    assert prbody.find(tmp_path, fetch=gh)[0].text == "docs"
    gh = FakeGitHub({"acme/.github": {"PULL_REQUEST_TEMPLATE/a.md": "a", "PULL_REQUEST_TEMPLATE/b.md": "b"}})
    with pytest.raises(prbody.PrBodyError, match="acme/.github has several"):
        prbody.find(tmp_path, fetch=gh)
    assert prbody.find(tmp_path, "b", fetch=gh)[0].text == "b"


def test_template_name_given_but_the_repository_has_none_asks_the_owner(tmp_path):
    git_repo(tmp_path)
    gh = FakeGitHub({"acme/.github": {".github/PULL_REQUEST_TEMPLATE/x.md": "x"}})
    assert prbody.find(tmp_path, "x", fetch=gh)[0].text == "x"


@pytest.mark.parametrize("gh,offline,remote,says", [
    (FakeGitHub({}), False, "https://github.com/acme/widgets", "neither this repository nor acme/.github"),
    (FakeGitHub(ORG, down=True), False, "https://github.com/acme/widgets", "couldn't be read (no network)"),
    (FakeGitHub(ORG), True, "https://github.com/acme/widgets", "--offline"),
    (FakeGitHub(ORG), False, None, "no git remote names its owner"),
])
def test_nothing_found(tmp_path, gh, offline, remote, says):
    git_repo(tmp_path, remote)
    t, note = prbody.find(tmp_path, offline=offline, fetch=gh)
    assert t is None and says in note


@pytest.mark.parametrize("url,expected", [
    ("https://github.com/acme/widgets.git", ("github.com", "acme")),
    ("https://user:token@github.com/acme/widgets", ("github.com", "acme")),
    ("git@github.com:acme/widgets.git", ("github.com", "acme")),
    ("ssh://git@github.com:22/acme/widgets.git", ("github.com", "acme")),
    ("https://ghe.example.org/Team/repo", ("ghe.example.org", "Team")),
    ("http://proxy@127.0.0.1:8080/git/acme/widgets", ("github.com", "acme")),
    ("/srv/git/widgets.git", None),
    ("file:///srv/git/acme/widgets.git", None),
])
def test_owner_of(url, expected):
    assert prbody.owner_of(url) == expected


def test_remote_option(tmp_path):
    git_repo(tmp_path, None)
    subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "upstream", "https://github.com/acme/w"], check=True)
    assert prbody.remote_url(tmp_path, None) == "https://github.com/acme/w"  # the only remote
    assert prbody.remote_url(tmp_path, "upstream") == "https://github.com/acme/w"
    assert prbody.remote_url(tmp_path, "origin") is None


def test_cli_prints_the_template_and_says_where_from(tmp_path, capsys):
    git_repo(tmp_path)
    (tmp_path / "pull_request_template.md").write_text("## Summary", encoding="utf-8")
    assert main(["--root", str(tmp_path), "pr-body"]) == 0
    out, err = capsys.readouterr()
    assert out == "## Summary\n"
    assert "the template of this repository, pull_request_template.md" in err


def test_cli_falls_back_to_key_value_lines(tmp_path, capsys):
    git_repo(tmp_path)
    assert main(["--root", str(tmp_path), "pr-body", "--offline"]) == 0
    out, err = capsys.readouterr()
    assert out == prbody.FALLBACK
    assert "AI-Generation:\n" in out and "Human-Review:\n" in out
    assert "printed the declaration" in err


def test_cli_several_templates_is_a_usage_error(tmp_path, capsys):
    git_repo(tmp_path)
    d = tmp_path / "PULL_REQUEST_TEMPLATE"
    d.mkdir()
    (d / "a.md").write_text("a", encoding="utf-8")
    (d / "b.md").write_text("b", encoding="utf-8")
    assert main(["--root", str(tmp_path), "pr-body"]) == 2
    assert "--template" in capsys.readouterr().err
    assert main(["--root", str(tmp_path), "pr-body", "--template", "a"]) == 0


def test_fallback_declaration_parses_as_a_declaration():
    """Filled in, the fallback's lines are read as a declaration; the comment's text isn't."""
    from aisignoff.history import parse_trailers
    filled = prbody.FALLBACK.replace("AI-Generation:\n", "AI-Generation: G3\n").replace(
        "Assisted-by:\n", "Assisted-by: Claude Opus 5.5 (Anthropic)\n")
    pieces = parse_trailers(filled, "test")
    assert [(p.level, p.names, p.problems) for p in pieces.values()] == [
        ("G3", ("Claude Opus 5.5 (Anthropic)",), ())]  # the human review is left empty; it has no AI review (0.37.0)


ORG_TEMPLATE = """## What does this PR change?

## AI declaration

<!-- Tick what applies.
     Opened by a bot or app account? Add a line "Responsible person: @login" below this comment. -->

Generation (tick exactly one):
- [ ] **G3** AI-autonomous
"""


def test_responsible_line_goes_below_the_comment_that_asks_for_it():
    out = prbody.with_responsible(ORG_TEMPLATE, "alice")
    assert ("below this comment. -->\n\nResponsible person: @alice\n\nGeneration (tick exactly one):" in out)
    assert prbody.with_responsible(out, "bob") == out  # one already


def test_responsible_line_at_the_end_and_as_a_placeholder():
    out = prbody.with_responsible(prbody.FALLBACK, None)
    assert out == prbody.FALLBACK + "\nResponsible person: @<human login>\n"
    from aisignoff.pullrequest import responsible_person, reviewer
    assert responsible_person(out) is None  # the placeholder is no login: the check fails until it's replaced
    assert reviewer(out, "app[bot]")[1]
    filled = out.replace("<human login>", "alice")
    assert reviewer(filled, "app[bot]") == ("alice", [], [])


def test_a_line_in_a_comment_or_code_block_doesnt_count():
    text = "<!-- Responsible person: @x -->\n```\nResponsible person: @y\n```\n"
    assert "\nResponsible person: @alice\n" in prbody.with_responsible(text, "alice")


@pytest.mark.parametrize("value,login", [("alice", "alice"), ("@Alice-B", "Alice-B")])
def test_responsible_login(value, login):
    assert prbody.responsible_login(value) == login


@pytest.mark.parametrize("value", ["renovate[bot]", "two words", "-x", ""])
def test_responsible_login_refused(value):
    with pytest.raises(prbody.PrBodyError):
        prbody.responsible_login(value)


def test_cli_responsible_option(tmp_path, capsys):
    git_repo(tmp_path)
    (tmp_path / "pull_request_template.md").write_text(ORG_TEMPLATE, encoding="utf-8")
    assert main(["--root", str(tmp_path), "pr-body", "--responsible", "@alice"]) == 0
    assert "\nResponsible person: @alice\n" in capsys.readouterr().out
    assert main(["--root", str(tmp_path), "pr-body", "--responsible", "dependabot[bot]"]) == 2


def test_cli_bot_option_adds_a_placeholder_also_to_the_fallback(tmp_path, capsys):
    git_repo(tmp_path)
    assert main(["--root", str(tmp_path), "pr-body", "--offline", "--bot"]) == 0
    out, err = capsys.readouterr()
    assert out.endswith("Assisted-by:\n\nResponsible person: @<human login>\n")
    assert "replace \"<human login>\"" in err


@pytest.mark.parametrize("account", [("my-agent[bot]", True), (None, True)])
def test_cli_detects_a_bot_account(tmp_path, capsys, monkeypatch, account):
    git_repo(tmp_path)
    (tmp_path / "pull_request_template.md").write_text(ORG_TEMPLATE, encoding="utf-8")
    monkeypatch.setattr(prbody, "gh_account", lambda host="github.com": account)
    assert main(["--root", str(tmp_path), "pr-body"]) == 0
    out, err = capsys.readouterr()
    assert "Responsible person: @<human login>" in out
    assert "a bot account" in err


def test_cli_person_account_gets_no_line(tmp_path, capsys):
    git_repo(tmp_path)
    (tmp_path / "pull_request_template.md").write_text(ORG_TEMPLATE, encoding="utf-8")
    assert main(["--root", str(tmp_path), "pr-body"]) == 0
    assert capsys.readouterr().out == ORG_TEMPLATE
