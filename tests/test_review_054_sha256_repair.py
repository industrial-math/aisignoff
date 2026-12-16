"""Historical folder repairs use full hashes for the repository's object format."""

import subprocess

import pytest

from test_review_018 import Repo, no_ci  # noqa: F401
from test_reviews_0331 import D0, TOML
from test_review_053_repair import broken_history, repair


@pytest.fixture
def sha256_repo(tmp_path, monkeypatch):
    monkeypatch.setenv('AISIGNOFF_NO_CACHE', '1')
    root = tmp_path / 'repo'
    root.mkdir()
    subprocess.run(['git', 'init', '-q', '--object-format=sha256', str(root)], check=True)
    repo = Repo(root, TOML)
    repo.write('a.py', ['a'])
    repo.sha = repo.commit('add file\n\n' + D0)
    return repo


def test_sha256_history_repair(sha256_repo):
    repo = sha256_repo
    bad = broken_history(repo)
    assert len(bad) == 64
    code, out = repo.cli('report', '--json')
    assert code == 2 and f'review-dir-at.{bad}' in out, out
    repair(repo, bad)
    for args in [('report', '--json'), ('lint',), ('badge', '--commits'), ('gc', '--dry-run')]:
        code, out = repo.cli(*args)
        assert code == 0, (args, out)


def test_sha256_repair_still_rejects_invalid_keys(sha256_repo):
    repo = sha256_repo
    for sha, message in [(repo.sha[:12], 'abbreviated'), (repo.sha[:40], 'first-parent'),
                         ('z' * 64, 'full hash'),
                         ('a' * 64, 'first-parent')]:
        repair(repo, sha)
        code, out = repo.cli('report', '--json')
        assert code == 2 and message in out, (sha, out)
    (repo.d / 'SIGNOFF.toml').write_text(TOML)
    repo.write('new.txt', ['new'])
    unchanged = repo.commit('new file\n\n' + D0)
    repair(repo, unchanged)
    code, out = repo.cli('report', '--json')
    assert code == 2 and 'does not add or change' in out, out
