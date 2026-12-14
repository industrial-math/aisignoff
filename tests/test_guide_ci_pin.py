"""GitHub Actions version lookup for the repository briefing."""
import json
import os
import shlex
import urllib.error

import pytest

from aisignoff import __version__, guide, prbody

REMOTE = ("github.com", "acme", "widget")
REPO = "repos/acme/widget/actions/variables/AISIGNOFF_VERSION"
ORG = "orgs/acme/actions/variables/AISIGNOFF_VERSION"


@pytest.fixture
def stub_gh(tmp_path, monkeypatch):
    calls = tmp_path / "calls"
    gh = tmp_path / "gh"
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(prbody.urllib.request, "urlopen", lambda *a, **k: pytest.fail("unexpected network request"))

    def stub(*replies):
        commands = []
        for endpoint, body, err in replies:
            commands.append(f"{endpoint}) printf '%s' {shlex.quote(body)}; "
                            f"printf '%s' {shlex.quote(err)} >&2; exit {int(bool(err))} ;;")
        gh.write_text("#!/bin/sh\n"
                      'for endpoint; do :; done\n'
                      f'printf "%s\\n" "$endpoint" >> {shlex.quote(str(calls))}\n'
                      'case "$endpoint" in\n' + "\n".join(commands) + "\n*) exit 99 ;;\nesac\n")
        gh.chmod(0o755)
        return calls

    return stub


def reply(value):
    return json.dumps({"name": "AISIGNOFF_VERSION", "value": value})


def test_repository_pin_wins(stub_gh):
    calls = stub_gh((REPO, reply(__version__), ""))
    assert guide.ci_pin(REMOTE) == (__version__, "acme/widget Actions variable `AISIGNOFF_VERSION`")
    assert calls.read_text().splitlines() == [REPO]


def test_org_pin_on_repository_404(stub_gh):
    calls = stub_gh((REPO, "", "gh: Not Found (HTTP 404)"), (ORG, reply("1.0.0rc9"), ""))
    out = "\n".join(guide.version_notes(REMOTE))
    assert "**WARNING: PR check expects `1.0.0rc9` (mismatch, from acme Actions variable" in out
    assert "rerun this guide" in out
    assert calls.read_text().splitlines() == [REPO, ORG]


@pytest.mark.parametrize("at,body,err,detail", [
    (ORG, "", "gh: Not Found (HTTP 404)", "absent from both"),
    (REPO, "", "gh: Forbidden (HTTP 403)", "token has Actions variable read access"),
    (ORG, "", "gh: Forbidden (HTTP 403)", "acme Actions variable `AISIGNOFF_VERSION` returned HTTP 403"),
    (REPO, "{", "", "invalid response"),
    (REPO, reply(""), "", "no usable version"),
])
def test_unknown_pin(stub_gh, at, body, err, detail):
    replies = [(REPO, "", "gh: Not Found (HTTP 404)")] if at == ORG else []
    calls = stub_gh(*replies, (at, body, err))
    out = "\n".join(guide.version_notes(REMOTE))
    assert "PR check version unknown" in out and detail in out
    assert calls.read_text().splitlines() == ([REPO, ORG] if at == ORG else [REPO])


def test_unreachable_github(stub_gh, monkeypatch):
    calls = stub_gh((REPO, "", "error connecting to api.github.com"))

    def unreachable(*args, **kwargs):
        raise urllib.error.URLError("network offline")

    monkeypatch.setattr(prbody.urllib.request, "urlopen", unreachable)
    pin, reason = guide.ci_pin(REMOTE)
    assert pin is None and "network offline" in reason
    assert calls.read_text().splitlines() == [REPO]


def test_token_without_gh(monkeypatch):
    monkeypatch.setattr(prbody.shutil, "which", lambda name: None)
    monkeypatch.setenv("GH_TOKEN", "test-token")

    def denied(request, *, timeout):
        assert request.full_url == f"https://api.github.com/{REPO}"
        assert request.headers["Authorization"] == "Bearer test-token"
        raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, None)

    monkeypatch.setattr(prbody.urllib.request, "urlopen", denied)
    pin, reason = guide.ci_pin(REMOTE)
    assert pin is None and "HTTP 403" in reason


def test_non_github_host_skips_api(stub_gh):
    calls = stub_gh()
    pin, reason = guide.ci_pin(("forge.example", "acme", "widget"))
    assert pin is None and "forge.example isn't github.com" in reason
    assert calls.read_text().splitlines() == ["forge.example"]  # auth probe only
