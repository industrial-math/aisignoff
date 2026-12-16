#!/usr/bin/env python3
"""Opt-in single-host advisory pilot. Run only from a separately trusted installation.

This does not establish a safe required check or merge authorization. See README.md.
"""
from __future__ import annotations

import argparse
import dataclasses
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from advisory_publisher import GhStatusHost, Snapshot, publish, _unique


def run(args, *, cwd=None, env=None):
    return subprocess.run(args, cwd=cwd, env=env, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=300).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--repository", required=True, help="GitHub OWNER/REPO")
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--evaluator", type=Path, required=True, help="trusted absolute aisignoff executable")
    parser.add_argument("--version", required=True, help="exact trusted aisignoff version")
    parser.add_argument("--lock-dir", type=Path, required=True, help="private shared directory for the sole publisher host")
    parser.add_argument("--protect-path", action="append", default=[])
    parser.add_argument("--publish-advisory", action="store_true", help="actually write explicitly advisory statuses")
    args = parser.parse_args()
    if not args.publish_advisory:
        parser.error("--publish-advisory is required to write advisory statuses")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repository) or args.pr < 1:
        parser.error("invalid repository or pull request")
    if not args.evaluator.is_absolute() or not args.evaluator.is_file():
        parser.error("the trusted evaluator must be an absolute executable path")
    if not args.lock_dir.is_absolute() or not args.lock_dir.is_dir():
        parser.error("the trusted lock directory must already exist")
    path = os.environ.get("PATH", "")
    if not path or any(not part or not os.path.isabs(part) for part in path.split(os.pathsep)):
        parser.error("PATH must contain only nonempty absolute directories")
    if any(not p or p.startswith("/") or "\\" in p or any(x in ("", ".", "..") for x in p.split("/")) for p in args.protect_path):
        parser.error("invalid trusted protected path")
    read_token = os.environ.get("AISIGNOFF_READ_TOKEN")
    write_token = os.environ.get("GH_TOKEN")
    if not read_token or not write_token or read_token == write_token:
        parser.error("provide distinct AISIGNOFF_READ_TOKEN and GH_TOKEN credentials")
    # Strip Git/Python environment overrides. Install and pin the interpreter and
    # its packages separately; the PR must never control this process or its PATH.
    allowed = ("PATH", "LANG", "LC_ALL", "TMPDIR", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "no_proxy", "SSL_CERT_FILE")
    env = {k: os.environ[k] for k in allowed if k in os.environ}
    write_env = dict(env, GH_HOST="github.com", GH_TOKEN=write_token)
    gh_config = tempfile.TemporaryDirectory(prefix="aisignoff-gh-config-")
    env["GH_CONFIG_DIR"] = gh_config.name
    write_env["GH_CONFIG_DIR"] = gh_config.name
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_HOST="github", GH_HOST="github.com", GH_TOKEN=read_token, AISIGNOFF_NO_CACHE="1")
    version = run([str(args.evaluator), "--version"], env=env).decode().strip()
    if version.split()[-1:] != [args.version]:
        raise ValueError("unexpected evaluator version")

    def gh(path, *flags):
        raw = run(["gh", "api", "--hostname", "github.com", *flags, path], env=env)
        return json.loads(raw)

    def metadata():
        repo = gh(f"repos/{args.repository}")
        pr = gh(f"repos/{args.repository}/pulls/{args.pr}")
        pages = gh(f"repos/{args.repository}/pulls?state=open&per_page=100", "--paginate", "--slurp")
        if not isinstance(pages, list) or not all(isinstance(page, list) for page in pages):
            raise ValueError("cannot enumerate open pull requests")
        if not isinstance(repo, dict) or repo.get("full_name") != args.repository or not isinstance(pr, dict):
            raise ValueError("invalid host metadata")
        if "body" not in pr:
            raise ValueError("missing PR body")
        body = pr["body"]
        if body is not None and not isinstance(body, str):
            raise ValueError("invalid PR body")
        base, head, user = pr.get("base"), pr.get("head"), pr.get("user")
        if not all(isinstance(x, dict) for x in (base, head, user)) or not isinstance(base.get("repo"), dict):
            raise ValueError("invalid PR refs")
        branch, base_sha, topic, author = base.get("ref"), base.get("sha"), head.get("sha"), user.get("login")
        if (pr.get("state") != "open" or type(pr.get("number")) is not int or pr["number"] != args.pr
                or base["repo"].get("full_name") != args.repository or branch != repo.get("default_branch")
                or not all(isinstance(x, str) and x for x in (branch, base_sha, topic, author))
                or not all(re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", x) for x in (base_sha, topic))
                or len(base_sha) != len(topic)):
            raise ValueError("PR metadata is not the expected default-branch proposal")
        all_prs = [p for page in pages for p in page]
        if any(not isinstance(p, dict) or type(p.get("number")) is not int or not isinstance(p.get("head"), dict) or p["number"] < 1 or not isinstance(p["head"].get("sha"), str) or not re.fullmatch(r"[0-9a-f]{%d}" % len(topic), p["head"]["sha"]) for p in all_prs):
            raise ValueError("malformed open pull request listing")
        matches = [p for p in all_prs if p["head"]["sha"] == topic]
        if len(matches) != 1 or matches[0].get("number") != args.pr:
            raise ValueError("shared or missing open head SHA")
        return branch, base_sha, topic, author, (body or "").encode("utf-8")

    # One lock for the whole repository: all status writers for this pilot MUST
    # use this same directory on the same host. GitHub does not enforce the lock.
    lockname = hashlib.sha256(args.repository.encode()).hexdigest() + ".lock"
    with (args.lock_dir / lockname).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        initial = metadata()
        branch, base, topic, author, body = initial
        with tempfile.TemporaryDirectory(prefix="aisignoff-trusted-pilot-") as temp:
            checkout = Path(temp) / "repo"
            git = ["git", "-c", "core.hooksPath=/dev/null", "-c", "credential.helper=!gh auth git-credential"]
            run([*git, "clone", "--no-checkout", "--no-tags", f"https://github.com/{args.repository}.git", str(checkout)], env=env)
            run([*git, "fetch", "--no-tags", "--no-recurse-submodules", "origin",
                 f"+refs/heads/{branch}:refs/remotes/origin/{branch}", f"+refs/pull/{args.pr}/head:refs/aisignoff/topic"], cwd=checkout, env=env)
            for ref, expected in ((f"refs/remotes/origin/{branch}", base), ("refs/aisignoff/topic", topic)):
                if run([*git, "rev-parse", ref], cwd=checkout, env=env).decode().strip() != expected:
                    raise ValueError("fetched ref does not match GitHub")
            run([*git, "checkout", "--detach", topic], cwd=checkout, env=env)
            description = Path(temp) / "description"
            description.write_bytes(body)
            command = [str(args.evaluator), "check-pr", "--base", base, "--topic", topic,
                       "--landing-branch", branch, "--author", author, "--pr-number", str(args.pr),
                       "--declare-from", str(description)]
            for path in args.protect_path:
                command.extend(("--protect-path", path))

            def evaluation():
                result = subprocess.run(command, cwd=checkout, env=env, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, timeout=300)
                data = json.loads(result.stdout, object_pairs_hook=_unique)
                if not isinstance(data, dict):
                    raise ValueError("invalid evaluator envelope")
                return data, result.returncode

            first, first_rc = evaluation()
            comparison, policies = first.get("comparison"), first.get("inherited_policies")
            if not isinstance(comparison, dict) or comparison.get("aisignoff") != args.version or not isinstance(policies, list):
                raise ValueError("incomplete evaluator identity")
            snapshot = Snapshot(args.repository, args.pr, base, topic, branch, author, hashlib.sha256(body).hexdigest(),
                                "github", args.version, tuple(args.protect_path), json.dumps(policies), json.dumps(comparison))
            # Independently re-run the trusted CLI on the pinned checkout and
            # compare both identities and verdicts, including policy revisions.
            def current_snapshot():
                if metadata() != initial:
                    raise ValueError("host proposal changed")
                fresh, rc = evaluation()
                if fresh != first or rc != first_rc or metadata() != initial:
                    raise ValueError("evaluation or inherited policy changed")
                return snapshot

            generation = os.urandom(16).hex()
            host = GhStatusHost(args.repository, current_snapshot, lambda value: value == generation, write_env)
            def second(_):
                fresh, rc = evaluation()
                if fresh != first or rc != first_rc:
                    raise ValueError("evaluation or inherited policy changed")
                return json.dumps(fresh), rc
            audit_id = hashlib.sha256(json.dumps({"snapshot": dataclasses.asdict(snapshot), "generation": generation}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            publish(host, snapshot, generation, second, audit_id=audit_id)
            print(f"Run audit digest: {audit_id}")
            print("Published two advisory statuses. Keep the legacy check required; freshness at merge is not guaranteed.")


if __name__ == "__main__":
    main()
