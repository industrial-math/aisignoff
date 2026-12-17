"""Regression cases for separate Candidate and Protection results on one pinned proposal."""
import hashlib
import json
import subprocess
import sys

import pytest

from test_review_018 import DECL, HIST, Repo, no_ci  # noqa: F401

CONFIG = "SIGNOFF.toml"
GATE = ".github/aisignoff-gate.toml"
STRICT = 'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\nmin-ai = "A1"\n'
STATIC = HIST.replace('[history]\nenabled = true\ndefault-branch = "main"', '') + 'AI-Review = "A0"\n'
MOVED = HIST + '[review]\ndir = "checks"\n'


def proposal(tmp_path, monkeypatch, config=HIST, **files):
    monkeypatch.delenv("GIT_HOST", raising=False)
    path = tmp_path / "project"
    path.mkdir()
    r = Repo(path, config)
    r.write("f.py", ["one"])
    for name, content in files.items():
        r.write(name, [content])
    r.commit("baseline\n\n" + DECL)
    r.g("switch", "-qc", "topic")
    return r


def check(r, expected, *, body=DECL, host="github", preview=False):
    desc = r.d.parent / "description"
    desc.write_bytes(body.encode())
    base = r.g("rev-parse", "origin/main" if preview else "main")
    topic = r.g("rev-parse", "topic")
    head = r.g("rev-parse", "HEAD")
    args = ("--preview-topic", topic) if preview else ()
    rc, out = r.cli("check-pr", "--base", base, "--topic", topic, "--landing-branch", "main",
                    "--declare-from", str(desc), "--author", "Dev", *args)
    result = json.loads(out)
    assert rc == result["candidate"]["status"], out
    assert (rc, result["protection"]["status"]) == expected, out
    if expected[1] != 2:
        assert (result["base"], result["topic"], result["candidate_commit"]) == (base, topic, head)
        assert result["description_sha256"] == hashlib.sha256(desc.read_bytes()).hexdigest()
        assert (result["git_host"], result["landing_branch"], result["author"]) == (host, "main", "Dev")
    return result


@pytest.mark.parametrize("old,new,applies", [(STATIC, STATIC, False), (STATIC, HIST, True),
                                              (HIST, STATIC, True), (HIST, HIST, True)])
def test_protects_whole_config_including_entry_and_exit(tmp_path, monkeypatch, old, new, applies):
    r = proposal(tmp_path, monkeypatch, old)
    r.write(CONFIG, [new, "# a comment"])
    r.commit("change policy")
    got = check(r, (0, int(applies)))["protection"]
    assert got["applicable"] is applies
    assert (CONFIG in got["changes"]) is applies


@pytest.mark.parametrize("host,path,status", [
    ("github", ".github/README.md", 0), ("github", "docs/CODEOWNERS", 1),
    ("forgejo", ".github/workflows/test.yml", 1), ("gitea", ".github/workflows/test.yml", 1),
    ("forgejo", ".forgejo/actions/tool/run.py", 1), ("forgejo", GATE, 1),
])
def test_host_selection_and_fallbacks(tmp_path, monkeypatch, host, path, status):
    r = proposal(tmp_path, monkeypatch)
    monkeypatch.setenv("GIT_HOST", host)
    r.write(path, [STRICT.replace("A1", "A0") if path == GATE else "new"])
    r.commit("host input")
    check(r, (0, status), host=host)


@pytest.mark.parametrize("value", ["", ".github", "../github", "a/b", "GitHub", "github "])
def test_invalid_host_only_blocks_protection(tmp_path, monkeypatch, value):
    r = proposal(tmp_path, monkeypatch)
    monkeypatch.setenv("GIT_HOST", value)
    r.commit("proposal")
    check(r, (0, 2))


@pytest.mark.parametrize('config', [HIST, STATIC], ids=['history', 'static'])
@pytest.mark.parametrize('body,expected', [(DECL, 0), ('AI-Generation: G9\n', 1)], ids=['valid', 'invalid'])
def test_legacy_lint_stdin_matches_file(tmp_path, monkeypatch, config, body, expected):
    r = proposal(tmp_path, monkeypatch, config)
    r.write('f.py', ['changed'])
    r.commit('proposal\n\n' + DECL)
    desc = tmp_path / 'description'
    desc.write_text(body)

    def run(source):
        return subprocess.run(
            [sys.executable, '-m', 'aisignoff', 'lint', '--base', 'main', '--declare-from', source, '--author', 'Dev'],
            cwd=r.d, input=body if source == '-' else None, capture_output=True, text=True,
        )

    from_file, from_stdin = run(str(desc)), run('-')
    assert from_file.returncode == from_stdin.returncode == expected
    assert (from_file.stdout, from_file.stderr) == (from_stdin.stdout, from_stdin.stderr)


def test_check_pr_refuses_merge_queue_context(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write(GATE, [STRICT])
    r.write('f.py', ['unreviewed'])
    r.commit('tighten gate and edit code')
    check(r, (1, 1))
    monkeypatch.setenv('GITHUB_REF', 'refs/heads/gh-readonly-queue/main/pr-1')
    result = check(r, (2, 2))
    assert 'does not support merge queue' in result['candidate']['output']


def test_gate_repair_on_adoption_and_new_minimum(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, STATIC, **{GATE: "[broken"})
    r.write(CONFIG, [HIST])
    r.write(GATE, [STRICT])
    r.commit("adopt history and repair gate")
    check(r, (1, 1))
    blob = r.g("rev-parse", "HEAD:" + GATE)
    r.write("reviews/new.toml", ['[[attestations]]', 'commit = "self"', f'path = "{GATE}"',
                                 f'blob = "{blob}"', 'AI-Review = "A1"', 'AI-Reviewed-by = "Reviewer"',
                                 'AI-Review-Findings = "none"'])
    r.commit("review the gate")
    check(r, (0, 1))


def test_reject_broken_gate_even_for_a_report_only_change(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{GATE: "[broken"})
    r.write("reviews/only.md", ["report"])
    r.commit("review")
    check(r, (1, 0), body="")


def test_branch_name_matters_even_at_same_tip(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("branch", "alias", "main")
    r.write(CONFIG, [HIST.replace('"main"', '"alias"')])
    r.commit("switch branch")
    check(r, (1, 1))


def test_dormant_self_cannot_be_activated_on_new_content(tmp_path, monkeypatch):
    dormant = '[[attestations]]\ncommit = "self"\npath = "f.py"\nAI-Review = "A1"\n' \
              'AI-Reviewed-by = "Reviewer"\nAI-Review-Findings = "major"'
    r = proposal(tmp_path, monkeypatch, **{"checks/old.toml": dormant, GATE: STRICT})
    r.write(CONFIG, [MOVED])
    r.write("f.py", ["two"])
    r.commit("activate old review and edit code")
    check(r, (1, 1))


def test_moved_report_is_not_fresh_evidence(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{"reviews/report.md": "old report"})
    r.write(CONFIG, [MOVED])
    r.g("mv", "reviews", "checks")
    r.write("f.py", ["changed"])
    r.commit("move and edit")
    blob = r.g("rev-parse", "HEAD:f.py")
    r.write("checks/new.toml", ['[[attestations]]', 'commit = "self"', 'path = "f.py"', f'blob = "{blob}"',
                                'AI-Review = "A2"', 'AI-Reviewed-by = "GPT Sol (OpenAI)"', 'AI-Review-Report = "checks/report.md"',
                                'AI-Review-Findings = "none"'])
    r.commit("cite an earlier report")
    check(r, (1, 1))
    record = r.d / "checks/new.toml"
    record.write_text(record.read_text().replace("checks/report.md", "checks/new.md"))
    r.write("checks/new.md", ["fresh report"])
    r.commit("cite a new report")
    check(r, (0, 1))


def test_folder_move_needs_one_commit_also_in_attached_preview(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{"reviews/a.md": "a", "reviews/b.md": "b"})
    (r.d / "checks").mkdir()
    r.write(CONFIG, [MOVED])
    r.g("mv", "reviews/a.md", "checks/a.md")
    r.commit("move a")
    r.g("revert", "--no-edit", "HEAD")
    (r.d / "checks").mkdir(exist_ok=True)
    r.write(CONFIG, [MOVED])
    r.g("mv", "reviews/b.md", "checks/b.md")
    r.commit("move b")
    r.g("mv", "reviews/a.md", "checks/a.md")
    r.commit("move a separately")
    check(r, (1, 1))
    r.g("update-ref", "refs/remotes/origin/main", "main")
    r.g("switch", "-q", "main")
    r.g("merge", "--no-ff", "-qm", "preview", "topic")
    check(r, (1, 1), preview=True)


def test_live_human_claim_survives_exit(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    sha = r.g("rev-parse", "HEAD")
    r.write(CONFIG, [HIST, "[[attestations]]", f'commit = "{sha}"', 'path = "f.py"',
                     'Human-Review = "H1"', 'Reviewed-by = "Jane"'])
    r.commit("attest\n\n" + DECL)
    r.g("switch", "-q", "topic")
    r.g("merge", "--ff-only", "main")
    r.g("rm", CONFIG)
    r.commit("remove config")
    check(r, (1, 1))


def test_nested_host_paths_and_ancestor_obstructions(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g("switch", "-q", "main")
    r.write("pkg[1]/SIGNOFF.toml", [HIST])
    r.write("pkg[1]/file", ["initial"])
    r.commit("nested project\n\n" + DECL)
    r.g("switch", "-q", "topic")
    r.g("merge", "--ff-only", "main")
    r.write("pkg[1]/SIGNOFF.toml", [HIST, "# comment"])
    r.write("pkg[1]/" + GATE, [STRICT.replace("A1", "A0")])
    r.write(".github/workflows/test.yml", ["fallback"])
    r.write(".forgejo", ["obstructs watched paths"])
    r.write("pkg[1]/.forgejo/actions/tool.py", ["ordinary project file"])
    r.commit("nested policy and host paths")
    monkeypatch.setenv("GIT_HOST", "forgejo")
    desc = tmp_path / "description"
    desc.write_text(DECL)
    rc, out = r.cli("--root", "pkg[1]", "check-pr", "--base", "main", "--landing-branch", "main",
                    "--topic", "topic", "--declare-from", str(desc), "--author", "Dev")
    got = json.loads(out)
    assert (rc, got["protection"]["status"]) == (0, 1), out
    paths = got["protection"]["changes"]
    assert "pkg[1]/SIGNOFF.toml" in paths and "pkg[1]/" + GATE in paths, out
    assert any(p.startswith(".github/workflows") for p in paths), out
    assert any(p.startswith(".forgejo") for p in paths), out
    assert not any(p.startswith("pkg[1]/.forgejo/") for p in paths), out


def test_extra_trusted_protection_path(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write('ci/verifier.py', ['changed'])
    r.commit('change verifier')
    desc = tmp_path / 'description'
    desc.write_text(DECL)
    rc, out = r.cli('check-pr', '--base', 'main', '--topic', 'topic', '--declare-from', str(desc), '--protect-path', 'ci')
    got = json.loads(out)
    assert rc == 0 and got['protection']['status'] == 1 and 'ci' in got['protection']['changes']
    rc, out = r.cli('check-pr', '--base', 'main', '--topic', 'topic', '--declare-from', str(desc), '--protect-path', '../ci')
    assert rc == 0 and json.loads(out)['protection']['status'] == 2


def test_protected_review_folder_does_not_change_candidate(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.commit('ordinary proposal')
    desc = tmp_path / 'description'
    desc.write_text(DECL)
    rc, out = r.cli('check-pr', '--base', 'main', '--topic', 'topic', '--declare-from', str(desc), '--protect-path', 'reviews')
    assert (rc, json.loads(out)['protection']['status']) == (0, 0), out


def test_host_review_folder_outside_workflows_is_allowed(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, HIST + '[review]\ndir = ".github/reviews"\n')
    r.commit('ordinary proposal')
    check(r, (0, 0))


def test_nested_root_symlink_is_not_followed(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g('switch', '-q', 'main')
    r.write('pkg/SIGNOFF.toml', [HIST])
    r.write('pkg/file', ['history'])
    r.write('other/file', ['static'])
    r.commit('history project')
    r.g('switch', '-q', 'topic')
    r.g('merge', '--ff-only', 'main')
    r.g('rm', '-r', 'pkg')
    (r.d / 'pkg').symlink_to('other', target_is_directory=True)
    r.commit('replace project root')
    desc = tmp_path / 'description'
    desc.write_text(DECL)
    rc, out = r.cli('--root', 'pkg', 'check-pr', '--base', 'main', '--topic', 'topic', '--declare-from', str(desc))
    got = json.loads(out)
    assert rc == 2 and got['protection']['status'] == 2 and 'symbolic link' in got['candidate']['output']


def test_candidate_report_and_comparison_use_candidate_policy(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{GATE: STRICT.replace('A1', 'A0')})
    r.write(GATE, [STRICT])
    r.write('f.py', ['changed'])
    r.commit('tighten and change')
    result = check(r, (1, 1))
    report = result['candidate']['report']
    assert report['pull_request']['applies'] is True
    assert any(item['errors'] for item in report['files'])
    identity = result['comparison']
    assert identity['candidate_tree'] == r.g('rev-parse', 'HEAD^{tree}')
    assert identity['base_tree'] == r.g('rev-parse', 'main^{tree}')
    assert identity['project_root'] == '.'
    assert identity['target_mode'] == identity['candidate_mode'] == 'history'
    assert {CONFIG, GATE, '.github/workflows'} <= set(identity['watched_paths'])


def test_observed_static_changes_are_diagnostic_only(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, STATIC)
    r.write(GATE, [STRICT])
    r.write('.github/workflows/new.yml', ['name: check'])
    r.commit('static gate and workflow')
    protection = check(r, (0, 0))['protection']
    assert protection['applicable'] is False and protection['changes'] == []
    changes = {entry['path']: entry for entry in protection['observed']['entries']}
    assert changes[GATE]['operation'] == 'added' and 'gate' in changes[GATE]['reasons']
    assert changes['.github/workflows/new.yml']['operation'] == 'added'
    assert 'host protection' in changes['.github/workflows/new.yml']['reasons']


def test_observed_changes_survive_unreadable_target(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.g('switch', '-q', 'main')
    r.write(CONFIG, ['[broken'])
    r.commit('broken target')
    r.g('switch', '-q', 'topic')
    r.g('merge', '--ff-only', 'main')
    r.write(CONFIG, [HIST])
    r.write('.git-blame-ignore-revs', ['# addition'])
    r.commit('repair config')
    protection = check(r, (2, 2))['protection']
    observed = protection['observed']
    assert not observed['complete']
    assert {CONFIG, '.git-blame-ignore-revs'} <= {entry['path'] for entry in observed['entries']}


def test_observed_reset_and_inheritance_explanations(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch, **{GATE: STRICT})
    cutoff = r.g('rev-parse', 'main')
    r.write(CONFIG, [HIST.replace('default-branch = "main"',
                                  f'default-branch = "main"\nai-reviews-since = "{cutoff}"')])
    r.write(GATE, [STRICT.replace('inherit = false', 'inherit = true')])
    r.commit('reset and inherit')
    observed = check(r, (1, 1))['protection']['observed']
    assert any('reviews and findings' in note for note in observed['notes'])
    assert any('inheritance' in note for note in observed['notes'])


@pytest.mark.parametrize('bad', ['.', '././'])
def test_project_root_is_not_an_ignore_revs_file(tmp_path, monkeypatch, bad):
    r = proposal(tmp_path, monkeypatch)
    r.write(CONFIG, [HIST.replace('default-branch = "main"',
                                  f'default-branch = "main"\nignore-revs-file = "{bad}"')])
    r.commit('invalid ignore path')
    assert check(r, (2, 1))['protection']['incomplete'] is True


def test_known_changes_survive_missing_description(tmp_path, monkeypatch):
    r = proposal(tmp_path, monkeypatch)
    r.write('.github/workflows/test.yml', ['name: check'])
    r.commit('workflow')
    code, output = r.cli('check-pr', '--base', 'main', '--topic', 'topic', '--declare-from', str(tmp_path / 'missing'))
    result = json.loads(output)
    assert code == result['protection']['status'] == 2
    assert '.github/workflows/test.yml' in {x['path'] for x in result['protection']['observed']['entries']}
