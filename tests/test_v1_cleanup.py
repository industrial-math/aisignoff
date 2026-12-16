"""Regression tests for the simpler declaration and axis rules."""
import json
from pathlib import Path

import pytest
from test_review_018 import Repo, no_ci  # noqa: F401

BASE = '''version = 4
[history]
enabled = true
[[annotations]]
path = "**"
AI-Generation = "G0"
Human-Review = "H1"
Reviewed-by = "Jane"
'''
GATE = '''version = 1
inherit = false
[[develop]]
path = "**"
min-tier = 0
[[review]]
path = "**"
min-ai = "A1"
min-human = "H2"
'''
DECL = 'AI-Generation: G0\nHuman-Review: H2\nReviewed-by: Jane\n'


def make_repo(tmp_path, config=BASE, gate=None):
    root = tmp_path / 'repo'
    root.mkdir()
    r = Repo(root, config)
    r.write('f', ['hello'])
    if gate:
        r.write('.github/aisignoff-gate.toml', gate.splitlines())
    r.commit('base')
    r.g('switch', '-qc', 'topic')
    return r


@pytest.mark.parametrize('name', ['ordinary.txt', 'Human-Review', 'AI-Generation'])
def test_gate_error_counts_only_its_explicit_axis(tmp_path, monkeypatch, name):
    monkeypatch.setenv('AISIGNOFF_NO_CACHE', '1')
    r = make_repo(tmp_path, gate=GATE)
    r.write(name, ['hello', 'edit'])
    r.commit('edit')
    body = tmp_path / 'body'
    body.write_text(DECL)
    code, out = r.cli('report', '--tree', '--json', '--declare-from', str(body), '--base', 'main')
    assert code == 0, out
    data = json.loads(out)
    part = next(file for file in data['children'] if file['path'] == name)['parts'][-1]
    assert 'at least A1' in part['errors'][0]
    assert [part['levels'][key] for key in ('AI-Generation', 'Human-Review', 'AI-Review')] == ['G0', 'H2', 'undeclared']


@pytest.mark.parametrize('history', [True, False])
def test_diff_declaration_forms_agree_and_never_consult_gate(tmp_path, monkeypatch, history):
    monkeypatch.setenv('AISIGNOFF_NO_CACHE', '1')
    config = BASE if history else BASE.replace('enabled = true', 'enabled = false') + '''AI-Review = "A1"
AI-Reviewed-by = "Reviewer"
AI-Review-Findings = "minor"
'''
    r = make_repo(tmp_path, config, '[broken')
    r.write('f', ['hello', 'edit'])
    r.commit('edit')
    body = tmp_path / 'body'
    body.write_text(DECL)
    flags = r.cli('diff', 'main', '--json', '-g', 'G0', '-H', 'H2', '--reviewed-by', 'Jane')
    desc = r.cli('diff', 'main', '--json', '--declare-from', str(body))
    assert flags[0] == desc[0] == 0, (flags, desc)
    a, b = json.loads(flags[1]), json.loads(desc[1])
    assert not a['problems'] and not b['problems']
    assert a['total']['levels_added'] == b['total']['levels_added']
    expected = {'A0': 1} if history else {'A1': 1}
    assert a['total']['levels_added']['AI-Review'] == expected
    assert a['total']['levels_added']['Findings'] == ({'F-': 1} if history else {'F1': 1})


def test_documented_isolated_history_adoption(tmp_path, monkeypatch):
    monkeypatch.setenv('AISIGNOFF_NO_CACHE', '1')
    r = make_repo(tmp_path)
    r.g('switch', '-q', 'main')
    (r.d / 'SIGNOFF.toml').unlink()
    r.write('existing.py', ['value = 1'])
    r.commit('unconfigured main')
    r.g('switch', '-qc', 'adoption')
    code, out = r.cli('init', '-g', 'G0', '-H', 'H1', '--reviewed-by', 'Jane', '--history', '--no-agents-md')
    assert code == 0, out
    assert not (r.d / 'AGENTS.md').exists()
    r.commit('adopt aisignoff')
    body = tmp_path / 'body'
    body.write_text('AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\n')
    code, out = r.cli('lint', '--base', 'main', '--declare-from', str(body))
    assert code == 0, out


def test_migration_uses_latest_cutoff_to_avoid_reviving_old_review(tmp_path, monkeypatch):
    from test_reviews_0331 import D0, TOML, owners
    monkeypatch.setenv('AISIGNOFF_NO_CACHE', '1')
    root = tmp_path / 'repo'
    root.mkdir()
    r = Repo(root, TOML)
    r.write('a.py', ['a'])
    target = r.commit('content\n\n' + D0)
    r.write('reviews/r.toml', ['version = 1', '[[attestations]]', f'commit = "{target}"',
            'AI-Review = "A1"', 'AI-Reviewed-by = "model, session"', 'AI-Review-Findings = "major"'])
    r.commit('review\n\n' + D0)
    config = r.d / 'SIGNOFF.toml'
    config.write_text(TOML + '[review]\ndir = "other"\n')
    earlier = r.commit('change active folder\n\n' + D0)
    r.g('mv', 'reviews', 'checks')
    config.write_text(TOML + '[review]\ndir = "checks"\n')
    latest = r.commit('move review\n\n' + D0)
    # Removing a former folder override with an earlier cutoff can activate a
    # previously reset record. A cutoff at the latest readable tip resets it.
    current = '[review]\ndir = "checks"\n'
    config.write_text(TOML.replace('[history]\n', f'[history]\nai-reviews-since = "{earlier}"\n') + current)
    assert owners(r) == [([[1, 1]], 'G0', 'A1', 'F2')]
    config.write_text(TOML.replace('[history]\n', f'[history]\nai-reviews-since = "{latest}"\n') + current)
    assert owners(r) == [([[1, 1]], 'G0', 'A0', 'F-')]
