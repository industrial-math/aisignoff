"""Advisory two-status publisher component, not a merge authorization service.

The caller MUST be separately trusted, obtain independent snapshots, and serialize
all publishers with durable fencing. This component does not install a workflow,
obtain credentials, persist locks, or eliminate GitHub's last-read/merge race.
Keep the legacy check required. Never run this module from proposal-controlled code.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any, Protocol


@dataclass(frozen=True)
class Snapshot:
    repository: str
    pr: int
    base: str
    topic: str
    landing_branch: str
    author: str
    description_sha256: str
    git_host: str
    # A caller-computed identity of trusted policy, paths, tool and integration.
    deployment_digest: str
    protected_paths: tuple[str, ...]
    inherited_policies_json: str
    comparison_json: str


class TrustedHost(Protocol):
    """Provided by trusted integration; every method must raise on uncertainty.

    snapshot independently reads current PR and trusted deployment/policy state.
    current_generation verifies a durable, fenced lease, across all publishers.
    post writes one named commit status; errors include ambiguous API outcomes.
    """

    def snapshot(self) -> Snapshot: ...
    def current_generation(self, generation: str) -> bool: ...
    def post(self, generation: str, sha: str, context: str, state: str, description: str) -> None: ...


CANDIDATE = "aisignoff / candidate (advisory)"
PROTECTION = "aisignoff / protection (advisory)"


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _verdicts(raw: str, exit_code: int, snapshot: Snapshot) -> tuple[int, int]:
    if not all(re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", x) for x in (snapshot.base, snapshot.topic)) or snapshot.base == snapshot.topic or not re.fullmatch(r"[0-9a-f]{64}", snapshot.description_sha256):
        raise ValueError("invalid snapshot object IDs or digest")
    obj = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(obj, dict):
        raise ValueError("invalid envelope")
    expected = {
        "base": snapshot.base, "topic": snapshot.topic,
        "candidate_commit": snapshot.topic, "landing_branch": snapshot.landing_branch,
        "author": snapshot.author, "description_sha256": snapshot.description_sha256,
        "git_host": snapshot.git_host,
    }
    comparison = json.loads(snapshot.comparison_json, object_pairs_hook=_unique)
    if not isinstance(comparison, dict) or set(comparison) != {"repository", "project_root", "object_format", "base_tree", "candidate_tree", "topic_tree", "target_mode", "candidate_mode", "watched_paths", "aisignoff", "pr_number"}:
        raise ValueError("invalid comparison identity")
    if type(snapshot.pr) is not int or snapshot.pr < 1 or comparison["pr_number"] != snapshot.pr or type(comparison["pr_number"]) is not int:
        raise ValueError("wrong pull request")
    if snapshot.git_host != "github" or comparison["repository"] != ["github.com", *snapshot.repository.split("/")]:
        raise ValueError("wrong comparison repository")
    if comparison["target_mode"] not in ("absent", "static", "history") or comparison["candidate_mode"] not in ("absent", "static", "history", "unreadable"):
        raise ValueError("invalid modes")
    fmt = comparison["object_format"]
    if fmt not in ("sha1", "sha256"):
        raise ValueError("unsupported object format")
    oid_len = 40 if fmt == "sha1" else 64
    if any(not isinstance(comparison[k], str) or not re.fullmatch(r"[0-9a-f]{%d}" % oid_len, comparison[k]) for k in ("base_tree", "candidate_tree", "topic_tree")) or any(len(x) != oid_len for x in (snapshot.base, snapshot.topic)):
        raise ValueError("wrong object format")
    if not isinstance(comparison["project_root"], str) or not comparison["project_root"] or not isinstance(comparison["aisignoff"], str) or not comparison["aisignoff"] or not isinstance(comparison["watched_paths"], list) or not all(isinstance(x, str) and x for x in comparison["watched_paths"]):
        raise ValueError("invalid comparison fields")
    expected["comparison"] = comparison
    expected["protected_paths"] = list(snapshot.protected_paths)
    expected["inherited_policies"] = json.loads(snapshot.inherited_policies_json, object_pairs_hook=_unique)
    if any(obj.get(k) != v for k, v in expected.items()):
        raise ValueError("snapshot mismatch")
    if type(obj["comparison"]["pr_number"]) is not int:
        raise ValueError("invalid pull request number type")
    candidate, protection = obj.get("candidate"), obj.get("protection")
    if not isinstance(candidate, dict) or not isinstance(protection, dict):
        raise ValueError("missing verdict")
    c, p = candidate.get("status"), protection.get("status")
    if type(c) is not int or c not in (0, 1, 2) or type(p) is not int or p not in (0, 1, 2):
        raise ValueError("invalid status")
    if type(exit_code) is not int or c != exit_code:
        raise ValueError("exit mismatch")
    if c == 0 and not isinstance(candidate.get("report"), dict):
        raise ValueError("missing candidate report")
    if not isinstance(candidate.get("output"), str) or not isinstance(protection.get("output"), str):
        raise ValueError("missing output")
    applicable, incomplete, changes = (protection.get(k) for k in ("applicable", "incomplete", "changes"))
    if type(applicable) is not bool or type(incomplete) is not bool or not isinstance(changes, list) or any(not isinstance(x, str) for x in changes):
        raise ValueError("invalid protection details")
    if applicable != ("history" in (comparison["target_mode"], comparison["candidate_mode"])):
        raise ValueError("wrong applicability")
    if (comparison["candidate_mode"] == "unreadable") != incomplete:
        raise ValueError("unreadable mode must be incomplete")
    if incomplete and not (c == 2 and p == 1 and applicable and changes):
        raise ValueError("invalid incomplete comparison")
    if not incomplete and ((p == 0 and changes) or (p == 1 and not (applicable and changes)) or (p == 2 and c != 2)):
        raise ValueError("inconsistent comparison")
    entries = protection.get("entries")
    if not isinstance(entries, list) or len(set(changes)) != len(changes) or any(not x for x in changes):
        raise ValueError("invalid changes")
    if len(entries) != len(changes):
        raise ValueError("incomplete entries")
    for entry, path in zip(entries, changes):
        if not isinstance(entry, dict) or entry.get("path") != path or entry.get("before") == entry.get("after"):
            raise ValueError("invalid entry")
        for side in (entry.get("before"), entry.get("after")):
            if side is not None and (not isinstance(side, list) or len(side) != 2 or not isinstance(side[0], str) or not re.fullmatch(r"[0-7]{6}", side[0]) or not isinstance(side[1], str) or not re.fullmatch(r"[0-9a-f]{%d}" % oid_len, side[1])):
                raise ValueError("invalid entry object")
    if not applicable and (changes or entries):
        raise ValueError("inapplicable change")
    return c, p


def publish(host: TrustedHost, snapshot: Snapshot, generation: str, evaluate: Any, *, audit_id: str = "") -> None:
    """Publish an advisory pair; raise on all errors, including uncertain writes.

    evaluate is a trusted callable returning (one JSON envelope, process exit).
    It runs after both pending writes. A successful return is not proof of freshness
    at merge: statuses are SHA-scoped and GitHub offers no atomic snapshot/merge.
    """
    def current() -> None:
        if host.current_generation(generation) is not True or host.snapshot() != snapshot:
            raise ValueError("stale snapshot or generation")

    if audit_id and not re.fullmatch(r"[0-9a-f]{64}", audit_id):
        raise ValueError("invalid audit ID")
    suffix = f" [{audit_id}]" if audit_id else ""
    current()
    host.post(generation, snapshot.topic, CANDIDATE, "pending", "Advisory evaluation running" + suffix)
    current()
    host.post(generation, snapshot.topic, PROTECTION, "pending", "Advisory evaluation running" + suffix)
    raw, exit_code = evaluate(snapshot)
    c, p = _verdicts(raw, exit_code, snapshot)
    current()
    host.post(generation, snapshot.topic, PROTECTION, ("success", "failure", "error")[p], "Advisory protection result" + suffix)
    # A changed generation must not publish the companion Candidate success.
    current()
    host.post(generation, snapshot.topic, CANDIDATE, ("success", "failure", "error")[c], "Advisory candidate result" + suffix)


class GhStatusHost:
    """Optional gh transport; trusted caller supplies authoritative reads and fencing.

    gh must be authenticated as the separately trusted App with commit-status write.
    No command is run by importing this module. The caller must enforce the
    prerequisites in TrustedHost; this transport cannot establish them itself.
    """

    def __init__(self, repository: str, snapshot: Any, current_generation: Any, environment: dict[str, str] | None = None):
        import re
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError("invalid repository")
        self.environment = environment
        self.repository = repository
        self._snapshot = snapshot
        self._current_generation = current_generation

    def snapshot(self) -> Snapshot:
        value = self._snapshot()
        if value.repository != self.repository:
            raise ValueError("wrong repository")
        return value

    def current_generation(self, generation: str) -> bool:
        return self._current_generation(generation) is True

    def post(self, generation: str, sha: str, context: str, state: str, description: str) -> None:
        if not self.current_generation(generation):
            raise ValueError("stale generation")
        import re
        import subprocess
        if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", sha):
            raise ValueError("invalid object ID")
        if context not in (CANDIDATE, PROTECTION) or state not in ("pending", "success", "failure", "error"):
            raise ValueError("invalid status")
        response = subprocess.run(["gh", "api", "--hostname", "github.com", "--method", "POST", f"repos/{self.repository}/statuses/{sha}",
                        "-f", f"state={state}", "-f", f"context={context}",
                        "-f", f"description={description}"],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, env=self.environment)
        try:
            acknowledgement = json.loads(response.stdout, object_pairs_hook=_unique)
        except (ValueError, TypeError) as exc:
            raise ValueError("invalid status acknowledgement") from exc
        if not isinstance(acknowledgement, dict) or acknowledgement.get("state") != state or acknowledgement.get("context") != context:
            raise ValueError("mismatched status acknowledgement")
