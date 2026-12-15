"""Compare small histories through the CLI and the review table without Git."""

from difflib import unified_diff
from itertools import combinations_with_replacement, product
import json
import os

import pytest

from aisignoff.config import Attestation
from aisignoff.history import History, Piece
from aisignoff.pullrequest import self_review
from generated_history import HistoryBuilder, Kind, actions


AXES = ("AI-Generation", "Human-Review", "AI-Review", "Findings")
SEEDS = (13, 61, 127)


def line_levels(report, repo):
    paths = repo.git("ls-tree", "-r", "--name-only", "HEAD").splitlines()
    paths = {path for path in paths if path != "SIGNOFF.toml" and not path.startswith("reviews/")}
    assert sorted(f["path"] for f in report["files"]) == sorted(paths)
    lines = {}
    for file in report["files"]:
        path = file["path"]
        seen = set()
        for part in file["parts"]:
            total = 0
            for lo, hi in part["runs"]:
                assert 1 <= lo <= hi, f"{path}:{lo}: invalid run {lo, hi}"
                for n in range(lo, hi + 1):
                    assert n not in seen, f"{path}:{n}: duplicate line"
                    seen.add(n)
                    lines[path, n] = tuple(part[axis] for axis in AXES)
                total += hi - lo + 1
            assert part["lines"] == total, f"{path}:{part['runs'][0][0]}: incorrect run total"
        count = repo.git("cat-file", "blob", f"HEAD:{path}").count("\n")
        missing = seen ^ set(range(1, count + 1))
        assert not missing, f"{path}:{min(missing) if missing else ''}: wrong line positions"
    return lines


def same_levels(before, after):
    for path, n in sorted(before.keys() | after.keys()):
        key = path, n
        assert before.get(key) == after.get(key), f"{path}:{n}: {before.get(key)} != {after.get(key)}"


def same_report(before, after, repo):
    # Check levels first so a cache discrepancy points to the first affected line.
    a, b = json.loads(before), json.loads(after)
    if a != b:
        same_levels(line_levels(a, repo), line_levels(b, repo))
    if before != after:
        diff = unified_diff(before.splitlines(), after.splitlines(), fromfile="cold", tofile="other", n=1)
        raise AssertionError("report JSON changed:\n" + "\n".join(line for _, line in zip(range(8), diff)))


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("index", range(int(os.environ.get("AISIGNOFF_GENERATED", "6"))))
def test_generated_history(tmp_path, seed, index):
    plan = actions(seed, index)
    try:
        repo = HistoryBuilder(tmp_path / "repo", plan)
        for action in plan:
            repo.step(action)
        repo.land()
        command = "report", "--json", "--landed"
        cold = repo.cli(*command)
        same_report(cold, repo.cli(*command), repo)
        same_report(cold, repo.cli(*command, cache=False), repo)
        squash = line_levels(json.loads(cold), repo)
        repo.git("branch", "-f", "main", "merged")
        repo.git("switch", "-q", "main")
        assert repo.git("rev-parse", "merged^{tree}") == repo.git("rev-parse", "squashed^{tree}")
        merged = line_levels(json.loads(repo.cli(*command)), repo)
        same_levels(squash, merged)

        rename = next(action for action in plan if action.kind in (Kind.RENAME, Kind.RENAME_EDIT))
        if not any(action.kind is Kind.DELETE and action.path == rename.other for action in plan):
            assert any(path == rename.other and levels[2:] == ("A1", "F2")
                       for (path, _), levels in merged.items()), f"{rename.other}: review lost across rename"
        old = rename.path
        for (path, n), levels in sorted(merged.items()):
            if path == old:
                assert levels[2:] == ("A0", "F-"), f"{path}:{n}: reused path inherited {levels[2:]}"

        dry_run = repo.cli("gc", "--dry-run")
        assert not repo.git("status", "--porcelain"), dry_run
        assert repo.cli("gc", "--dry-run") == dry_run
        repo.cli("gc")
        if index % 6 == 2:
            assert not (repo.path / "reviews/content.toml").exists(), dry_run
        same_levels(merged, line_levels(json.loads(repo.cli(*command)), repo))
    except AssertionError as error:
        pytest.fail(f"seed={seed}, history={index}\n" + "\n".join(map(str, plan)) + f"\n{error}", pytrace=False)


# Model the contract with numeric depths, severity ranks, and names by entry index.
# Group ordinals can tie; the reset applies to AI records only. Use separate tables
# for human review, AI review and findings so the findings anchor never drives A.
SEVERITIES = ("none", "trivial", "minor", "major", "critical")


def review_table(entries, groups, cutoff):
    human = [(1, -1), *((depth, n) for n, (depth, _, _) in enumerate(entries) if depth)]
    h_depth, h_name = sorted(human)[-1]
    surviving = [n for n, (_, depth, _) in enumerate(entries) if depth and groups[n] > cutoff]
    a_depth = max((entries[n][1] for n in surviving), default=0)
    winners = [n for n in surviving if entries[n][1] == a_depth]
    a_names = tuple(str(n) for n in winners if groups[n] == groups[winners[-1]])
    with_findings = [n for n in surviving if entries[n][2] is not None]
    findings = None
    if with_findings:
        anchor = sorted(with_findings, key=lambda n: (entries[n][1], groups[n]))[-1]
        findings = SEVERITIES[max(entries[n][2] for n in with_findings if groups[n] >= groups[anchor])]
    return f"H{h_depth}", (str(h_name),), f"A{a_depth}", a_names, findings


def test_review_reduction_table():
    # H1 can tie the owner. The three A depths, a missing finding, and all
    # severities exercise independence of A and F, including trivial vs none.
    alphabet = [(0, 0, None), (1, 0, None), (3, 0, None), (2, 1, 3)]
    alphabet += [(0, depth, severity) for depth in (1, 2, 3) for severity in (None, 0, 1, 2, 3, 4)]
    owner = {0: Piece("G0", (), "owner", "commit"), 1: Piece("H1", ("-1",), "owner", "commit"),
             2: Piece("A0", (), "owner", "commit")}
    # _combine takes only surviving reviews. Use the production cutoff predicate
    # to select AI records before exercising that reducer.
    history = object.__new__(History)
    history.order = {str(n): n for n in range(3)}
    for length in range(4):
        for groups in combinations_with_replacement(range(length), length):
            if groups and set(groups) != set(range(groups[-1] + 1)):
                continue
            for entries in product(alphabet, repeat=length):
                for cutoff in (-1, *sorted(set(groups))):
                    history.ai_since = cutoff
                    reviews = []
                    for n, (h, a, f) in enumerate(entries):
                        pieces = {}
                        if h:
                            pieces[1] = Piece(f"H{h}", (str(n),), "record", "attestation")
                        if a and not history.ai_reviews_reset(str(groups[n])):
                            pieces[2] = Piece(f"A{a}", (str(n),), "record", "attestation",
                                              findings=None if f is None else SEVERITIES[f])
                        reviews.append(pieces)
                    _, human, ai = history._combine(owner, reviews, {}, None, "owner", ats=list(groups))
                    actual = human.level, human.names, ai.level, ai.names, ai.findings
                    assert actual == review_table(entries, groups, cutoff), (entries, groups, cutoff)


def test_proposal_reduction_takes_the_least_reviewed_landing_path():
    paths = ("a", "a", "b", "untouched")
    severities = (None, "major", "none", "minor")
    a0 = Piece("A0", (), "description", "declared")
    populations = ((), (("a", True),), (("a", True), ("b", True)), (("a", False), ("b", True)))
    for depths in product(range(4), repeat=len(paths)):
        records = [Attestation(index=n + 1, path=path, blob=None, filename="reviews/own.toml", commit="self",
                               values={"AI-Review": f"A{depth}", "AI-Reviewed-by": str(n),
                                       "AI-Review-Findings": severities[depth]})
                   for n, (path, depth) in enumerate(zip(paths, depths)) if depth]
        # Raw findings are independent of whether the named path lands a line.
        found = [severities[depth] for depth in depths if depth]
        severity = max(found, key=SEVERITIES.index, default=None)
        for population in populations:
            maxima = [max((depth for path, depth in zip(paths, depths) if path == name), default=0)
                      if eligible else 0 for name, eligible in population]
            level = min(maxima, default=0)
            names = tuple(str(n) for n, depth in enumerate(depths) if level and depth == level)
            ai, raw = self_review(records, a0, lambda: population)
            assert (ai.level, ai.names, raw) == (f"A{level}", names, severity), (depths, population)
