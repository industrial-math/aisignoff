"""An attached preview binds to the independently fetched default tip."""

import pytest
from test_review_041_self_blobs import DECL, branch, repo  # noqa: F401


def attached(repo):
    repo.g('update-ref', 'refs/remotes/origin/main', 'main')
    branch(repo)
    repo.g('switch', '-q', 'main')
    repo.g('merge', '-q', '--no-ff', '-m', 'preview', 'pr')


def check(repo, base='origin/main'):
    return repo.cli('lint', '--declare-from', repo.desc, '--base', base, '--preview-topic', 'pr')


def test_attached_preview_of_fresh_target_passes(repo):
    attached(repo)
    code, out = check(repo)
    assert code == 0, out


def test_attached_preview_of_older_target_fails(repo):
    attached(repo)
    preview = repo.g('rev-parse', 'HEAD')
    repo.g('switch', '-qc', 'advance', 'origin/main')
    repo.write('new', ['new'])
    repo.commit('advance\n\n' + DECL)
    repo.g('update-ref', 'refs/remotes/origin/main', 'HEAD')
    repo.g('switch', '-q', 'main')
    assert repo.g('rev-parse', 'HEAD') == preview
    code, out = check(repo)
    assert code == 1 and 'preview is stale' in out, out


def test_intermediate_base_behind_remote_does_not_skip_binding(repo):
    attached(repo)
    repo.g('switch', '-qc', 'advance', 'origin/main')
    repo.write('new', ['new'])
    intermediate = repo.commit('advance\n\n' + DECL)
    repo.write('newer', ['newer'])
    repo.commit('advance again\n\n' + DECL)
    repo.g('update-ref', 'refs/remotes/origin/main', 'HEAD')
    repo.g('switch', '-q', 'main')
    code, out = check(repo, intermediate)
    assert code == 1 and 'target moved' in out, out


def test_missing_or_already_landed_remote_keeps_stale_refusal(repo):
    attached(repo)
    old = repo.g('rev-parse', 'origin/main')
    repo.g('update-ref', 'refs/remotes/origin/main', 'HEAD')
    code, out = check(repo, old)
    assert code == 1 and 'target moved' in out, out
    repo.g('update-ref', '-d', 'refs/remotes/origin/main')
    code, out = check(repo, old)
    assert code == 1 and 'target moved' in out, out


def test_attached_preview_requires_the_independent_topic(repo):
    attached(repo)
    code, out = repo.cli('lint', '--declare-from', repo.desc, '--base', 'origin/main',
                         '--preview-topic', 'main')
    assert code == 1 and "parents don't match" in out, out


def test_attached_preview_with_dirty_input_still_fails(repo):
    attached(repo)
    repo.write('a.py', ['uncommitted'])
    code, out = check(repo)
    assert code == 1 and 'clean checkout' in out, out


def test_detached_preview_keeps_existing_selection(repo):
    attached(repo)
    old = repo.g('rev-parse', 'origin/main')
    repo.g('switch', '-q', '--detach')
    code, out = check(repo, old)
    assert code == 1 and 'target moved' in out, out


def test_queue_stays_nonbinding(repo, monkeypatch):
    attached(repo)
    monkeypatch.setenv('GITHUB_REF', 'refs/heads/gh-readonly-queue/main/pr-1')
    code, out = check(repo)
    assert code == 0, out
