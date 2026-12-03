"""Reproduce the 0.28.7 contract findings in independent Git repositories."""

import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile


CHECKOUT = Path(__file__).resolve().parents[2]
DECLARATION = "AI-Generation: G0\nHuman-Review: H0\nReviewed-by: Sam\nAI-Review: A0"
CONFIG = 'version = 4\n[history]\ndefault-branch = "main"\n'


def run(args, *, stdin=None, env=None, pick=None, expected=0):
    print("$ " + shlex.join(args), flush=True)
    if stdin is not None:
        print("stdin: " + repr(stdin))
    result = subprocess.run(args, input=stdin, env=env, encoding="utf-8", capture_output=True)
    if result.stdout and pick:
        print(json.dumps(pick(json.loads(result.stdout)), ensure_ascii=False))
    elif result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="")
    print(f"exit {result.returncode}")
    if expected is not None:
        assert result.returncode == expected, (args, result.returncode)
    return result.stdout.strip()


def cli(*args, environment=None, **options):
    env = {**os.environ, "UV_PROJECT": str(CHECKOUT), "UV_NO_PROGRESS": "1"}
    env.pop("UV_NATIVE_TLS", None)
    if environment:
        print("environment: " + shlex.join(f"{k}={v}" for k, v in environment.items()))
        env.update(environment)
    return run(("uv", "run", "--locked", "aisignoff", *args), env=env, **options)


def git(*args):
    return run(("git", *args))


def write(name, content):
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def commit(subject, body=DECLARATION):
    git("add", "-A")
    git("commit", "-qm", subject, "-m", body)
    return git("rev-parse", "HEAD")


def init(*, body=DECLARATION, author="Sam", config=CONFIG):
    git("init", "-qb", "main")
    git("config", "user.name", author)
    git("config", "user.email", "sam@example.invalid")
    write("SIGNOFF.toml", config)
    write("code.txt", "original line\nsecond original line\n")
    return commit("Initial content", body)


def code_parts(report):
    file = next(item for item in report["files"] if item["path"] == "code.txt")
    return [
        {key: part[key] for key in ("runs", "AI-Review", "AI-Reviewed-by", "Findings", "errors")}
        for part in file["parts"]
    ]


def record_move():
    init()
    for name, findings in (("older-a", "none"), ("older-b", "none"), ("newest", "critical")):
        cli("attest", "code.txt", "-a", "A1", "--findings", findings,
            "--ai-reviewed-by", "Reviewer", "--to", f"reviews/{name}.toml")
        commit(f"Add {name} review")
    assert Path("reviews/older-a.toml").read_bytes() == Path("reviews/older-b.toml").read_bytes()
    print("The two older records have identical bytes.")
    cli("report", "--json", pick=code_parts)
    git("mv", "reviews", "reports")
    write("SIGNOFF.toml", CONFIG + '[review]\ndir = "reports"\n')
    commit("Move review folder without changing any record")
    git("diff", "--name-status", "-M", "HEAD^", "HEAD")
    cli("lint")
    cli("report", "--json", pick=code_parts)


def side_blob():
    init(body=DECLARATION.replace("A0", "A1") + "\nAI-Reviewed-by: First reviewer"
              + "\nAI-Review-Findings: critical")
    git("switch", "-qc", "topic")
    write("code.txt", "original line\nside draft line\n")
    checked = commit("Side version of code")
    git("switch", "-q", "main")
    git("merge", "--no-ff", "--no-commit", "topic")
    write("code.txt", "original line\nsecond original line\nside draft line\n")
    commit("Merge with additional lines")
    git("show", f"{checked}:code.txt")
    git("show", "HEAD:code.txt")
    cli("report", "--json", pick=code_parts)
    cli("attest", "code.txt", "--at", checked, "-a", "A1", "--findings", "none",
        "--ai-reviewed-by", "Second reviewer", "--to", "reviews/side.toml")
    commit("Record review of side version")
    cli("lint")
    cli("report", "--json", pick=code_parts)


def topic_merge():
    initial = init()
    git("switch", "-qc", "nested")
    write("code.txt", "nested change\nsecond original line\n")
    commit("Nested change")
    git("switch", "-qc", "topic", initial)
    git("merge", "--no-ff", "--no-commit", "nested")
    write("code.txt", "nested change\nagent wrote this at the merge\n")
    topic_merge_commit = commit("Real topic branch merge",
                                DECLARATION.replace("G0", "G3\nAssisted-by: Model"))
    git("log", "-1", "--format=%B")
    cli("lint", "--base", "main", "--declare-from", "-", stdin=DECLARATION, expected=None)
    git("commit", "--allow-empty", "-qm", "One more commit")
    cli("lint", "--base", "main", "--declare-from", "-", stdin=DECLARATION, expected=None)
    git("switch", "-q", "main")
    git("merge", "--no-ff", "--no-commit", topic_merge_commit)
    commit("Land the original topic merge with the accepted declaration")
    cli("report", "--json", pick=lambda j: {
        "generation": j["files"][0]["AI-Generation"], "runs": j["files"][0]["parts"][0]["runs"],
    })


def reviewer_word():
    init(body="""- [x] **G0** Human
- [x] **H0** Checked the result
- [x] **A2** Models supported: example
AI-Review-Findings: none
""")
    git("log", "-1", "--format=%B")
    cli("lint", expected=None)
    cli("report", "--json", pick=code_parts)


def cache_locale():
    where = Path("café")
    where.mkdir()
    os.chdir(where)
    init()
    env = {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0", "AISIGNOFF_NO_CACHE": "1"}
    cli("report", "--json", environment=env, pick=code_parts)
    env["AISIGNOFF_NO_CACHE"] = "0"
    cli("report", "--json", environment=env, expected=None, pick=code_parts)


def report_errors():
    init()
    write("reviews/bad.toml", """[[attestations]]
commit = "1234567"
AI-Review = "A1"
AI-Reviewed-by = "Reviewer"
AI-Review-Findings = "none"
""")
    commit("Land a review record with a missing target")
    cli("lint", expected=None)
    cli("report", "--json", pick=lambda j: {
        "keys": list(j), "file_errors": [f["errors"] for f in j["files"]],
    })
    cli("report", "--tree", "--json", pick=lambda j: {"keys": list(j), "errors": j["errors"]})
    cli("diff", "HEAD^", "--json", pick=lambda j: {"problems": j["problems"]})


def badge_boundary():
    init()
    git("switch", "-qc", "topic")
    write("code.txt", "topic line\n")
    other = commit("Change on topic")
    git("switch", "-q", "main")
    write("SIGNOFF.toml", CONFIG + f'require-trailers-since = "{other}"\n')
    commit("Set a non-default-branch cutoff")
    cli("lint", expected=None)
    cli("badge", "--commits", "--out", ".git/badges", expected=None)


def bot_author():
    init(author="checks[bot]", body="""- [x] **G0** Human
- [x] **H0** Checked the result
- [x] **A0** No independent review
""")
    cli("lint", expected=None)
    cli("report", "--json", pick=lambda j: j["files"][0]["Reviewed-by"])


CASES = {
    "record_move": record_move,
    "side_blob": side_blob,
    "topic_merge": topic_merge,
    "reviewer_word": reviewer_word,
    "cache_locale": cache_locale,
    "report_errors": report_errors,
    "badge_boundary": badge_boundary,
    "bot_author": bot_author,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="*", metavar="CASE", help=", ".join(CASES))
    args = parser.parse_args()
    unknown = set(args.cases) - CASES.keys()
    if unknown:
        parser.error("unknown cases: " + ", ".join(sorted(unknown)))
    cwd = Path.cwd()
    git("--version")
    cli("--version")
    for name in args.cases or CASES:
        print(f"\n=== {name} ===", flush=True)
        with tempfile.TemporaryDirectory(prefix=f"aisignoff-{name}-", dir="/tmp") as repo:
            os.chdir(repo)
            try:
                CASES[name]()
            finally:
                os.chdir(cwd)


if __name__ == "__main__":
    main()
