"""A protected mapping repairs the review folder of a historical configuration."""

import pytest
from test_reviews_0331 import D0, TOML, desc, repo  # noqa: F401


def broken_history(repo):
    repo.write('reviews/r.toml', ['version = 1', '[[attestations]]', f'commit = "{repo.sha}"',
               'AI-Review = "A1"', 'AI-Reviewed-by = "GPT Sol 6 (OpenAI), new session"',
               'AI-Review-Findings = "major"'])
    repo.commit('review\n\n' + D0)
    (repo.d / 'SIGNOFF.toml').write_text(TOML + '[review\n')
    bad = repo.commit('broken config\n\n' + D0)
    (repo.d / 'SIGNOFF.toml').write_text(TOML)
    repo.commit('restore config\n\n' + D0)
    return bad


def repair(repo, sha, folder='reviews'):
    text = TOML.replace('[history]\n', f'[history]\nreview-dir-at.{sha} = "{folder}"\n')
    (repo.d / 'SIGNOFF.toml').write_text(text)


def test_invalid_history_can_be_repaired(repo):
    bad = broken_history(repo)
    code, out = repo.cli('report', '--json')
    assert code == 2 and f'review-dir-at.{bad}' in out, out
    repair(repo, bad)
    for args in [('report', '--json'), ('lint',), ('badge', '--commits'), ('gc', '--dry-run')]:
        code, out = repo.cli(*args)
        assert code == 0, (args, out)


def test_only_a_commit_that_changed_the_config_can_be_repaired(repo):
    repo.write('new.txt', ['new'])
    unchanged = repo.commit('new file\n\n' + D0)
    repair(repo, unchanged)
    code, out = repo.cli('report', '--json')
    assert code == 2 and unchanged in out and 'does not add or change' in out, out


def test_repair_is_protected(repo, tmp_path):
    bad = broken_history(repo)
    repo.g('switch', '-qc', 'repair')
    repair(repo, bad)
    repo.commit('repair')
    code, out = repo.cli('lint', '--declare-from', desc(tmp_path), '--base', 'main')
    assert code == 1 and '--allow-protected-change' in out, out
    code, out = repo.cli('lint', '--declare-from', desc(tmp_path), '--base', 'main', '--allow-protected-change')
    assert code == 0, out


@pytest.mark.parametrize('folder', ['', 'reviews'])
def test_readable_file_can_be_overridden(repo, folder):
    first = repo.g("rev-parse", "HEAD^1")
    repair(repo, first, folder)
    code, out = repo.cli('report', '--json')
    assert code == 0, out


def test_abbreviation_and_off_chain_fail(repo):
    repair(repo, repo.sha[:12])
    code, out = repo.cli('report', '--json')
    assert code == 2 and 'abbreviated' in out, out
    repair(repo, 'a' * 40)
    code, out = repo.cli('report', '--json')
    assert code == 2 and 'first-parent' in out, out


def test_exact_move_at_invalid_config_keeps_review_date(repo):
    from test_reviews_0331 import owners
    repo.write('reviews/r.toml', ['version = 1', '[[attestations]]', f'commit = "{repo.sha}"',
               'AI-Review = "A1"', 'AI-Reviewed-by = "GPT Sol 6 (OpenAI), new session"',
               'AI-Review-Findings = "major"'])
    repo.commit('review\n\n' + D0)
    repo.g('mv', 'reviews', 'checks')
    (repo.d / 'SIGNOFF.toml').write_text(TOML + '[review]\ndir = "checks"\n[broken\n')
    bad = repo.commit('move and broken config\n\n' + D0)
    (repo.d / 'SIGNOFF.toml').write_text(TOML + '[review]\ndir = "checks"\n')
    repo.commit('fix config\n\n' + D0)
    text = (repo.d / 'SIGNOFF.toml').read_text().replace('[history]\n',
        f'[history]\nreview-dir-at.{bad} = "checks"\n')
    (repo.d / 'SIGNOFF.toml').write_text(text)
    assert owners(repo)[0][2:] == ('A1', 'F2')


def test_repairs_recompute_review_order_with_a_warm_blame_cache(repo, monkeypatch):
    import json
    repo.write('a.py', ['reviewed'])
    repo.write('reviews/r.toml', ['version = 1', '[[attestations]]', 'commit = "self"', 'path = "a.py"',
               'AI-Review = "A1"', 'AI-Reviewed-by = "GPT Sol 6 (OpenAI), new session"',
               'AI-Review-Findings = "major"'])
    repo.commit('review\n\n' + D0)
    repo.g('mv', 'reviews', 'checks')
    (repo.d / 'SIGNOFF.toml').write_text(TOML + '[review]\ndir = "checks"\n[broken\n')
    bad = repo.commit('move\n\n' + D0)
    repo.write('a.py', ['reviewed', 'later'])
    repo.commit('later line\n\n' + D0)
    (repo.d / 'SIGNOFF.toml').write_text(TOML + '[review]\ndir = "checks"\n')
    repo.commit('fix\n\n' + D0)
    def run(folder):
        text = TOML.replace('[history]\n', f'[history]\nreview-dir-at.{bad} = "{folder}"\n')
        (repo.d / 'SIGNOFF.toml').write_text(text + '[review]\ndir = "checks"\n')
        code, out = repo.cli('report', '--json')
        assert code == 0, out
        return json.loads(out)
    monkeypatch.delenv('AISIGNOFF_NO_CACHE')
    before = run('checks')
    warm = run('')
    monkeypatch.setenv('AISIGNOFF_NO_CACHE', '1')
    cold = run('')
    assert before != warm  # The inactive folder re-dates the self record on reactivation.
    assert warm == cold


def test_repair_in_nested_project_names_its_own_config(repo):
    repo.write('sub/SIGNOFF.toml', [TOML])
    repo.write('sub/a.py', ['first'])
    repo.commit('nested project\n\n' + D0)
    repo.write('sub/reviews/r.toml', ['version = 1', '[[attestations]]', f'commit = "{repo.sha}"',
               'AI-Review = "A1"', 'AI-Reviewed-by = "GPT Sol 6 (OpenAI), new session"',
               'AI-Review-Findings = "major"'])
    repo.commit('review\n\n' + D0)
    repo.write('sub/SIGNOFF.toml', [TOML, '[broken'])
    bad = repo.commit('broken nested config\n\n' + D0)
    repo.write('sub/SIGNOFF.toml', [TOML])
    repo.commit('fix nested config\n\n' + D0)
    root = repo.d / 'sub'
    (root / 'SIGNOFF.toml').write_text(TOML.replace('[history]\n',
        f'[history]\nreview-dir-at.{bad} = "reviews"\n'))
    code, out = repo.cli('--root', 'sub', 'report', '--json')
    assert code == 0, out
