"""Independent protected-change and candidate checks."""
import json
from test_review_018 import Repo, HIST, DECL


def repo_at(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    r = Repo(root, HIST)
    r.write('f.py', ['value = 1'])
    r.commit('file\n\n' + DECL)
    r.g('switch', '-qc', 'topic')
    return r


def test_protection_ignores_candidate_exclude_and_ordinary_changes(tmp_path):
    r = repo_at(tmp_path)
    r.write('SIGNOFF.toml', [HIST.replace('[history]', 'exclude = ["**"]\n[history]')])
    r.write('f.py', ['value = 2'])
    r.commit('change config and code\n\n' + DECL)
    code, out = r.cli('protect', '--base', 'main')
    assert code == 1 and 'protected change' in out, out
    code, out = r.cli('protect', '--base', 'HEAD')
    assert code == 2 and 'same commit' in out, out


def test_gate_and_ignore_changes_include_deletions_and_renames(tmp_path):
    r = repo_at(tmp_path)
    r.write('.github/aisignoff-gate.toml', ['version = 1'])
    r.write('.git-blame-ignore-revs', ['# addition'])
    r.commit('gate and ignore')
    code, out = r.cli('protect', '--base', 'main')
    assert code == 1 and '.github/aisignoff-gate.toml' in out and '.git-blame-ignore-revs' in out, out
    r.g('switch', '-q', 'main')
    r.g('merge', '-q', '--ff-only', 'topic')
    r.g('switch', '-qc', 'rename')
    r.g('mv', '.github/aisignoff-gate.toml', '.github/old-gate.toml')
    r.g('rm', '.git-blame-ignore-revs')
    r.commit('remove gate and ignore')
    code, out = r.cli('protect', '--base', 'main')
    assert code == 1 and '.github/aisignoff-gate.toml' in out and '.git-blame-ignore-revs' in out, out


def test_noop_invalid_candidate_and_unknown_base(tmp_path):
    r = repo_at(tmp_path)
    r.write('SIGNOFF.toml', [HIST + '\n# comment'])
    r.commit('comment\n\n' + DECL)
    code, out = r.cli('protect', '--base', 'main')
    assert code == 1 and "SIGNOFF.toml" in out, out
    r.write('SIGNOFF.toml', ['[broken'])
    r.commit('invalid config')
    code, out = r.cli('protect', '--base', 'main')
    assert code == 1 and 'unreadable' in out, out
    assert r.cli('protect', '--base', 'missing')[0] == 2


def test_target_cannot_be_candidate_head_on_checked_out_main(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    r = Repo(root, HIST)
    r.write('SIGNOFF.toml', [HIST.replace('default-branch = "main"', 'default-branch = "other"')])
    r.commit('protected change')
    code, out = r.cli('protect', '--base', 'HEAD')
    assert code == 2 and 'same commit' in out, out


def test_initial_adoption_and_candidate_branch_do_not_skip_check(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    r = Repo(root, HIST)
    r.g('rm', 'SIGNOFF.toml')
    r.commit('remove config')
    r.g('branch', 'other')
    r.write('other-file', ['main advances'])
    r.commit('advance')
    r.g('switch', '-qc', 'proposal')
    r.write('SIGNOFF.toml', [HIST.replace('default-branch = "main"', 'default-branch = "other"')])
    r.write('f.py', ['extra'])
    r.commit('adopt and edit')
    code, out = r.cli('protect', '--base', 'main')
    assert code == 1 and 'SIGNOFF.toml' in out, out


def test_stale_topic_and_verified_preview(tmp_path):
    r = repo_at(tmp_path)
    r.write('f.py', ['value = 2'])
    r.commit('edit')
    r.g('switch', '-q', 'main')
    r.write('other.py', ['more'])
    r.commit('advance main')
    r.g('switch', '-q', 'topic')
    code, out = r.cli('protect', '--base', 'main')
    assert code == 2 and 'target moved' in out, out
    r.g('merge', '-q', '--no-ff', 'main', '-m', 'sync')
    assert r.cli('protect', '--base', 'main')[0] == 0
    r.g('switch', '-q', '--detach', 'main')
    r.g('merge', '-q', '--no-ff', 'topic', '-m', 'preview')
    assert r.cli('protect', '--base', 'main', '--preview-topic', 'topic')[0] == 0


def test_candidate_gate_is_used_separately_from_protection(tmp_path):
    gate = '''version = 1
inherit = false
[[develop]]
path = "**"
[[review]]
path = "**"
min-ai = "A1"
'''
    r = repo_at(tmp_path)
    r.g('switch', '-q', 'main')
    r.write('.github/aisignoff-gate.toml', [gate])
    r.commit('strict gate\n\n' + DECL)
    r.g('switch', '-q', 'topic')
    r.g('merge', '-q', '--no-ff', 'main', '-m', 'sync')
    r.write('.github/aisignoff-gate.toml', [gate.replace('A1', 'A0')])
    r.write('f.py', ['value = 2'])
    r.commit('weaken policy and edit\n\n' + DECL)
    desc = tmp_path / 'description'
    desc.write_text(DECL)
    code, out = r.cli('check-pr', '--base', 'main', '--declare-from', str(desc), '--author', 'Dev')
    assert code == 0 and json.loads(out)['candidate']['status'] == 0, out
    code, out = r.cli('protect', '--base', 'main')
    assert code == 1 and '.github/aisignoff-gate.toml' in out, out


def test_candidate_history_target_is_not_silently_replaced(tmp_path):
    r = repo_at(tmp_path)
    r.g('branch', 'other', 'main')
    r.write('SIGNOFF.toml', [HIST.replace('default-branch = "main"', 'default-branch = "missing"')])
    r.commit('unreadable candidate history')
    desc = tmp_path / 'description'
    desc.write_text(DECL)
    code, out = r.cli('check-pr', '--base', 'main', '--declare-from', str(desc), '--author', 'Dev')
    assert code == 1 and "candidate's default branch" in json.loads(out)['candidate']['output'], out
