"""aisignoff guide: the role guides for AI agents, the AGENTS.md section and the Claude skills."""
import re
import shlex
from pathlib import Path

import pytest

from aisignoff import __version__, gate, guide, history, prbody
from aisignoff.cli import _parser, main
from aisignoff.guide import MARK_BEGIN, MARK_END
from test_review_018 import Repo

HISTORY = 'version = 4\n[history]\nenabled = true\n'
RULES = """
[[model]]
name = "Editor"
tier = 1

[[develop]]
path = "**"
min-tier = 1

[[review]]
path = "**"
"""


@pytest.mark.parametrize("role,must", [
    ("dev", ["Human-Review:", "Leave AI review fields", "leave the H boxes unticked", "aisignoff pr-body"]),
    ("review", ["findings and change nothing", "critical", "major", "minor", "trivial",
                "attest --self", "--findings", "F0", "F3", "F-"]),
])
def test_guide_text(role, must):
    text = guide.text(role)
    assert f"AIsignoff {__version__}" in text
    assert "{{" not in text
    assert "## Protected settings" in text
    for phrase in must:
        assert phrase in text


@pytest.mark.parametrize("role", guide.ROLES)
def test_shell_examples_parse(role):
    parser = _parser()
    commands = []
    for block in re.findall(r"^```bash\n(.*?)^```$", guide.text(role), re.M | re.S):
        for line in block.replace("\\\n", "").splitlines():
            if line.startswith("aisignoff "):
                command = line.partition(" > ")[0]  # redirection belongs to the shell
                commands.append(parser.parse_args(shlex.split(command, comments=True)[1:]))
    assert commands
    if role == "review":
        record, = commands
        assert record.self and record.findings == "none"
        assert record.finding == ["minor=src/solver.py", "major=src/input.py"]


def test_key_line_example_declares_generation():
    declaration, = re.findall(r"^```text\n(.*?)^```$", guide.text("dev"), re.M | re.S)
    pieces = history.parse_trailers(declaration, "developer guide")
    assert set(pieces) == {0}
    assert pieces[0].level == "G3"
    assert pieces[0].names == ("<model name and version> (<vendor>) [effort=<effort>]",)


def test_guide_unknown_role():
    with pytest.raises(ValueError):
        guide.text("boss")


def test_guide_prints_repository_settings(tmp_path, capsys):
    (tmp_path / "SIGNOFF.toml").write_text(
        'version = 4\nexclude = ["reviews/**"]\n[history]\nenabled = true\n', encoding="utf-8")
    assert main(["--root", str(tmp_path), "guide", "--role", "dev"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("# AIsignoff guide for the developing agent")
    assert "merge or squash commit: **the pull request description declares the change**" in out
    assert "`reviews/**`" in out


def test_guide_without_or_with_broken_signoff_toml(tmp_path, capsys):
    assert main(["--root", str(tmp_path), "guide", "--role", "dev"]) == 0
    assert "No `SIGNOFF.toml` here" in capsys.readouterr().out
    (tmp_path / "SIGNOFF.toml").write_text("version = 1\n", encoding="utf-8")
    assert main(["--root", str(tmp_path), "guide", "--role", "dev"]) == 0
    assert "doesn't load" in capsys.readouterr().out


def test_guide_needs_something_to_do(tmp_path):
    assert main(["--root", str(tmp_path), "guide"]) == 2


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_EVENT_PATH", raising=False)
    monkeypatch.setattr(gate, "_org_cache", {})
    return Repo(tmp_path, HISTORY)


def run_guide(repo, capsys, *args, role="dev"):
    assert main(["--root", str(repo.d), "guide", "--role", role, *args]) == 0
    return capsys.readouterr().out


def test_base_snapshot_for_both_roles(repo, capsys):
    gatefile = repo.d / gate.FILE
    gatefile.parent.mkdir()
    gatefile.write_text('version = 1\ninherit = false\n' + RULES)
    signoff = repo.d / "SIGNOFF.toml"
    signoff.write_text(HISTORY + '[review]\ndir = "audit/base reviews"\n')
    base = repo.commit("base policy")
    repo.g("update-ref", "refs/remotes/origin/main", base)
    repo.g("switch", "-qc", "feature")
    # Leave the local main behind the remote-tracking ref, then commit a different policy on the feature.
    repo.g("branch", "-f", "main", "HEAD^")
    gatefile.write_text(gatefile.read_text().replace("min-tier = 1", "min-tier = 2"))
    signoff.write_text(HISTORY + '[review]\ndir = ""\n')
    feature = repo.commit("branch policy")
    gatefile.write_text("invalid working-tree policy")

    for role in guide.ROLES:
        out = run_guide(repo, capsys, role=role)
        assert f"Target base: `origin/main` at `{base}`" in out
        assert "- develop `**`: min-tier 1" in out
        assert "- develop `**`: min-tier 2" not in out
        assert "the review folder (disabled in the working tree)" in out
        assert "The review folder is `audit/base reviews/`" in out
        assert f"`{gate.FILE}` from base commit `{base}`" in out
        assert "Organisation lookup disabled" in out
        assert out.index("## This repository") < out.index("## The gate")
        if role == "review":
            assert "review_dir='audit/base reviews'" in out
            assert ' --to "${review_dir}/pull12.toml"' in out
        assert out.endswith(guide.text(role, "audit/base reviews").split("\n\n", 1)[1])

    assert repo.g("status", "--short") == f"M {gate.FILE}"
    out = run_guide(repo, capsys, "--base", "feature", role="review")
    assert f"Target base: `feature` at `{feature}`" in out
    assert "- develop `**`: min-tier 2" in out
    assert "AI attestation is unavailable" in out
    assert "review_dir=REVIEW_DIR" in out

    assert main(["--root", str(repo.d), "guide", "--role", "dev", "--base", "missing", "--skills"]) == 2
    assert "does not name a local commit" in capsys.readouterr().err
    assert not (repo.d / ".claude").exists()
    assert main(["--root", str(repo.d), "guide", "--base", "HEAD", "--skills"]) == 2


def test_base_ref_identifies_head_local_and_preview(repo, capsys):
    sha = repo.g("rev-parse", "HEAD")
    assert f"Target base: `main` at `{sha}`" in run_guide(repo, capsys)
    repo.g("switch", "-qc", "feature")
    assert f"`main` at `{sha}`" in run_guide(repo, capsys)
    repo.g("branch", "-D", "main")
    out = run_guide(repo, capsys)
    assert "Working-tree preview" in out and "fetch" in out.lower()


def test_static_base_skips_gate_lookup(repo, capsys, monkeypatch):
    path = repo.d / "SIGNOFF.toml"
    path.write_text("version = 4\n")
    repo.commit("static base")
    path.write_text(HISTORY)
    monkeypatch.setattr(gate, "load", lambda *args: pytest.fail("static base looked up gate"))
    out = run_guide(repo, capsys)
    assert "history enabled there" in out
    assert "declarations are per file" in out


def test_bad_base_config_does_not_report_working_tree_rules(repo, capsys):
    path = repo.d / "SIGNOFF.toml"
    path.write_text("invalid TOML")
    repo.commit("broken base")
    path.write_text(HISTORY)
    out = run_guide(repo, capsys)
    assert "`SIGNOFF.toml` of the target base doesn't load" in out
    assert "## The gate" not in out


@pytest.mark.parametrize("inherit,body,expected", [
    ("true", None, ("Optional organisation gate returned HTTP 404", "private file")),
    # a required default that isn't found makes the repository's own rules unusable: Candidate 1, as check-pr gives
    ('"required"', None, ("Gate unresolved", "check that the token may read it", "Candidate fails (1)")),
    ("true", prbody.Unreachable("network offline"), ("Gate unresolved", "network offline", "exit 2")),
    ("true", b"version = [", ("Gate unresolved", "invalid TOML", "corrects its default", "exit 2")),
    ("true", b"version = 99", ("Gate unresolved", "needs a newer AIsignoff", "exit 2")),
    ("false", None, ("Organisation lookup disabled",)),
])
def test_gate_default_diagnostics(repo, monkeypatch, capsys, inherit, body, expected):
    repo.g("remote", "add", "origin", "https://github.com/acme/widget.git")
    monkeypatch.setattr(guide, "ci_pin", lambda remote: (None, "unavailable in test"))

    def fetch(*args):
        assert inherit != "false", "disabled inheritance made an organisation request"
        if isinstance(body, Exception):
            raise body
        return body

    monkeypatch.setattr(prbody, "fetch_github", fetch)
    repo.write(gate.FILE, [f"version = 1\ninherit = {inherit}", RULES])
    repo.commit("gate")
    out = run_guide(repo, capsys)
    assert all(phrase in out for phrase in expected)


@pytest.mark.parametrize("inherit", ["true", '"required"'])
def test_non_github_gate(repo, capsys, monkeypatch, inherit):
    repo.g("remote", "add", "origin", "https://forge.example/acme/widget")
    monkeypatch.setattr(prbody, "gh_signed_in", lambda host: False)
    repo.write(gate.FILE, [f"version = 1\ninherit = {inherit}", RULES])
    repo.commit("gate")
    out = run_guide(repo, capsys)
    assert "forge.example isn't github.com" in out
    if inherit == "true":
        assert "no default lookup" in out
        assert "Optional inheritance uses the repository gate" in out
    else:
        assert "sign gh in to that host" in out and "Candidate fails (1)" in out


def test_invalid_repository_gate(repo, capsys):
    repo.write(gate.FILE, ["version = 1", "broken TOML"])
    repo.commit("broken gate")
    out = run_guide(repo, capsys)
    assert "Gate unresolved" in out and "invalid TOML" in out and "Candidate fails (1)" in out
    assert "The gate's rules can't be used: correct .github/aisignoff-gate.toml" in out


def test_pin_mismatch_leaves_guide_advisory(repo, capsys, monkeypatch):
    monkeypatch.setattr(guide, "ci_pin", lambda remote: ("1.0.0rc9", "test variable"))
    assert "**WARNING: PR check expects `1.0.0rc9`" in run_guide(repo, capsys)


@pytest.mark.parametrize("repository_gate", [False, True])
def test_effective_gate_sources(repo, capsys, monkeypatch, repository_gate):
    repo.g("remote", "add", "origin", "https://github.com/acme/widget")
    monkeypatch.setattr(guide, "ci_pin", lambda remote: (__version__, "test variable"))
    model = '\n[[model]]\nname = "Writer"\ntier = {}\n'
    org = 'version = 1\n' + model.format(1) + RULES
    monkeypatch.setattr(prbody, "fetch_github", lambda *args: org.encode())
    if repository_gate:
        repo.write(gate.FILE, ['version = 1', model.format(3), '[[develop]]\npath = "src/**"\nmin-tier = 3'])
        repo.commit("override model and development rule")
    out = run_guide(repo, capsys)
    effective = gate.load(repo.d, repo.g("rev-parse", "HEAD"))
    assert gate.summary(effective, sources=True).rstrip() in out
    assert "acme/.github/aisignoff/gate.toml" in out
    assert "Organisation defaults use owner `acme`" in out
    assert "pr-body --remote upstream" in out
    assert "PR check expects" in out and "(match," in out
    if repository_gate:
        assert "Writer [effort=...]`: tier 3" in out and "min-tier 3" in out
        assert gate.FILE in effective.models[-1].source
    else:
        assert "Writer [effort=...]`: tier 1" in out and "Repository gate: none" in out


def test_init_points_agents_md(tmp_path):
    assert main(["--root", str(tmp_path), "init"]) == 0
    text = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    begin, pointer, end = text[text.index(MARK_BEGIN):].splitlines()
    assert (begin, end) == (MARK_BEGIN, MARK_END)
    assert "version pinned by this repository's CI" in pointer
    assert "`aisignoff guide --role dev` for writing" in pointer
    assert "`aisignoff guide --role review` for independent review" in pointer
    assert "A reviewer changes no reviewed content." in pointer
    assert __version__ not in pointer
    assert not (tmp_path / "CLAUDE.md").exists()  # only added to when it exists


def test_init_no_agents_md(tmp_path):
    assert main(["--root", str(tmp_path), "init", "--no-agents-md"]) == 0
    assert not (tmp_path / "AGENTS.md").exists()


def test_agents_md_appended_once_and_updated(tmp_path):
    agents, claude = tmp_path / "AGENTS.md", tmp_path / "CLAUDE.md"
    agents.write_text("# Ours\n\nRun the tests.", encoding="utf-8")
    claude.write_text("Be brief.\n", encoding="utf-8")
    assert main(["--root", str(tmp_path), "guide", "--agents-md"]) == 0
    first = agents.read_text(encoding="utf-8")
    assert first.startswith("# Ours\n\nRun the tests.\n\n" + MARK_BEGIN)
    assert MARK_BEGIN in claude.read_text(encoding="utf-8")
    assert main(["--root", str(tmp_path), "guide", "--agents-md"]) == 0
    assert agents.read_text(encoding="utf-8") == first  # idempotent
    # an old section is replaced, what surrounds it is kept
    agents.write_text(f"before\n{MARK_BEGIN}\nold text\n{MARK_END}\nafter\n", encoding="utf-8")
    assert guide.add_pointer(agents, create=True) == "updated"
    text = agents.read_text(encoding="utf-8")
    assert text.startswith("before\n") and text.endswith(f"{MARK_END}\nafter\n") and "old text" not in text


def test_agents_md_crlf_and_links(tmp_path, capsys):
    agents = tmp_path / "AGENTS.md"
    claude = tmp_path / "CLAUDE.md"
    gemini = tmp_path / "GEMINI.md"
    claude.symlink_to(agents.name)
    gemini.symlink_to(agents.name)
    example = f"# Ours\r\n\r\n```markdown\r\n{MARK_BEGIN}\r\nExample\r\n{MARK_END}\r\n```\r\n\r\n"
    agents.write_bytes(f"{example}{MARK_BEGIN}\r\n## AI signoff\r\n{MARK_END}\r\nKeep these.\r\n".encode())
    args = ["--root", str(tmp_path), "guide", "--agents-md"]
    assert main(args) == 0
    assert "Updated the AIsignoff section in" in capsys.readouterr().out
    snippet = guide.AGENTS_SNIPPET.replace("\n", "\r\n")
    expected = f"{example}{snippet}Keep these.\r\n".encode()
    assert main(args) == 0
    assert "up to date" in capsys.readouterr().out
    for path in (claude, gemini):
        assert path.readlink() == Path("AGENTS.md")
        assert path.read_bytes() == expected


@pytest.mark.parametrize("custom", [False, True])
def test_skills(tmp_path, monkeypatch, custom):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "repo"
    root.mkdir()
    args = ["--root", str(root), "guide", "--skills"]
    if custom:
        args.append("elsewhere")
    directory = tmp_path / "elsewhere" if custom else root / ".claude" / "skills"
    assert main(args) == 0
    snapshots = {}
    for role in guide.ROLES:
        path = directory / f"aisignoff-{role}" / "SKILL.md"
        snapshots[path] = path.read_bytes()
        head, body = snapshots[path].decode().split("\n---\n", 1)
        assert head.startswith(f'---\nname: aisignoff-{role}\ndescription: "')
        command = f"aisignoff guide --role {role}"
        label = f"**Offline snapshot generated by AIsignoff {__version__}.**"
        assert body.index(command) < body.index(label) < body.index(guide.text(role))
    assert main(args) == 0
    assert {path: path.read_bytes() for path in snapshots} == snapshots
