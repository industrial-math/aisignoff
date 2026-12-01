"""Exercise the release and its first parent through their installed CLI entry points."""

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

TOOL = str(Path(sys.argv[1]).resolve())
BASE = "version = 4\nexclude = ['SIGNOFF.toml']\n[history]\nenabled = true\n"
G0 = "AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Human\nAI-Review: A0"
G1 = G0.replace("AI-Generation: G0", "AI-Generation: G1\nAssisted-by: Claude Opus")
G3 = G1.replace("G1", "G3")
A1 = 'AI-Review = "A1"\nAI-Reviewed-by = ["New session"]\n'


def run(args, cwd, **options):
    return subprocess.run(args, cwd=cwd, capture_output=True, timeout=30, **options)


def git(repo, *args, **options):
    result = run(["git", *args], repo, check=True, **options)
    return result.stdout.decode("utf-8", "surrogateescape").rstrip("\n")


def cli(repo, *args, **options):
    return run([TOOL, *args], repo, **options)


def detail(result):
    lines = result.stderr.decode("utf-8", "backslashreplace").strip().splitlines()
    if not lines:
        lines = result.stdout.decode("utf-8", "backslashreplace").strip().splitlines()
    heading = "traceback; " if any("Traceback" in line for line in lines) else ""
    return f"{result.returncode} ({heading}{lines[-1] if lines else 'no message'})"


def init(repo):
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Reviewer fixture")
    git(repo, "config", "user.email", "fixture@example.test")
    (repo / "SIGNOFF.toml").write_text(BASE, encoding="utf-8")


def commit(repo, title, declaration=G0, *extra):
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", f"{title}\n\n{declaration}", *extra)
    return git(repo, "rev-parse", "HEAD")


def report(repo, path):
    result = cli(repo, "report", "--json")
    if result.returncode:
        return detail(result)
    data = json.loads(result.stdout)
    file = next(f for f in data["files"] if f["path"] == path)
    levels = " ".join(str(file[key]) for key in ("AI-Generation", "Human-Review", "AI-Review", "Findings"))
    errors = " | ".join(file["errors"])
    return f"{levels}" + (f" ({errors})" if errors else "")


def record(repo, owner, name="later", findings="critical"):
    (repo / "reviews").mkdir(exist_ok=True)
    (repo / "reviews" / f"{name}.toml").write_text(
        f'[[attestations]]\ncommit = "{owner}"\n{A1}AI-Review-Findings = "{findings}"\n',
        encoding="utf-8",
    )


def inline_attestation(repo):
    """The two reviewers saw the same blob, and the scoped review was recorded later."""
    init(repo)
    (repo / "f.txt").write_text("one\n", encoding="utf-8")
    sha = commit(repo, "Add file")
    blob = git(repo, "rev-parse", "HEAD:f.txt")
    old = (
        f'attestations = [{{ path = "f.txt", blob = "{blob}", '
        '"AI-Review" = "A1", "AI-Reviewed-by" = ["First new session"], '
        '"AI-Review-Findings" = "none" }]\n'
    )
    (repo / "SIGNOFF.toml").write_text(BASE.replace("[history]", old + "[history]"), encoding="utf-8")
    commit(repo, "Record first review")
    record(repo, sha)
    commit(repo, "Record later review")
    print("R1 Later scoped critical after inline whole-file none (expect F3):", report(repo, "f.txt"))


def merge_writer(repo):
    """The topic's final change was a rename; its earlier change wrote the bytes."""
    init(repo)
    (repo / "original.bin").write_bytes(b"\0old content")
    commit(repo, "Start")
    git(repo, "switch", "-qc", "topic")
    (repo / "original.bin").write_bytes(b"\0new content")
    commit(repo, "Generate binary", G3)
    git(repo, "mv", "original.bin", "renamed.bin")
    commit(repo, "Rename without editing")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "--no-ff", "-qm", f"Merge\n\n{G1}", "topic")
    print("R2 G3 binary edited then renamed inside a G1 merge (expect G3):", report(repo, "renamed.bin"))


def reused_binary_name(repo):
    init(repo)
    (repo / "original.bin").write_bytes(b"\0old content")
    commit(repo, "Start")
    git(repo, "switch", "-qc", "topic")
    (repo / "original.bin").write_bytes(b"\0human-edited original")
    commit(repo, "Edit original", G1)
    (repo / "other.bin").write_bytes(b"\0unrelated generated binary")
    commit(repo, "Generate other binary", G3)
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "--no-ff", "-qm", f"Merge\n\n{G1}", "topic")
    before = report(repo, "original.bin")
    git(repo, "rm", "-q", "other.bin")
    commit(repo, "Remove other file")
    git(repo, "mv", "original.bin", "other.bin")
    commit(repo, "Move original to now-unused path")
    print("R12 R100 binary rename onto a formerly used pathname (expect G1 both times):",
          before, "->", report(repo, "other.bin"))


def bot_review(repo):
    init(repo)
    (repo / "f.txt").write_text("one\n", encoding="utf-8")
    msg = "- [x] **G0** Human\n- [x] **H1** Checked\n- [x] **A0** No independent AI review"
    commit(repo, "Bot squash", msg, "--author=example[bot] <bot@example.test>")
    result = cli(repo, "report", "--tree", "--json")
    data = json.loads(result.stdout)
    file = next(f for f in data["children"] if f["path"] == "f.txt")
    print("R3 Missing bot reviewer (expect G0, undeclared H, A0):", json.dumps(file["levels"], sort_keys=True))
    print("   ", report(repo, "f.txt"))


def model_names(repo):
    init(repo)
    (repo / "f.txt").write_text("one\n", encoding="utf-8")
    msg = G1.replace("AI-Review: A0", "AI-Review: A2") + (
        "\nAI-Reviewed-by: Claude Opus, https://example.test/review"
        "\nAI-Reviewed-by: Anthropic, https://example.test/review"
        "\nAI-Review-Findings: none"
    )
    commit(repo, "Same model plus provider only", msg)
    print("R4 A2 names the writer and a provider with no model (expect lint 1):", detail(cli(repo, "lint")))
    print("   ", report(repo, "f.txt"))
    (repo / "g.txt").write_text("different models\n", encoding="utf-8")
    wrapped = msg.split("\nAI-Reviewed-by:", 1)[0].replace("Claude Opus", "Cursor (Claude Opus)")
    wrapped += "\nAI-Reviewed-by: Cursor (GPT Sol), https://example.test/review\nAI-Review-Findings: none"
    commit(repo, "Different models using the same editor", wrapped)
    print("R13 Cursor (Claude Opus) vs Cursor (GPT Sol) (expect A2 F0 without an error):", report(repo, "g.txt"))


def successive_corrections(repo):
    init(repo)
    (repo / "f.txt").write_text("one\n", encoding="utf-8")
    bad_h = G0.replace("\nReviewed-by: Human", "")
    original = commit(repo, "Needs a human name", bad_h)
    first = cli(repo, "correct", original, "-H", "H1", "--reviewed-by", "Human")
    second = cli(repo, "correct", original, "-g", "G1", "--assisted-by", "Claude Opus")
    print("R5 Successive H then G correction (expect 0, 0 and G1):", detail(first), detail(second))
    print("   ", report(repo, "f.txt"))
    (repo / "g.txt").write_text("two\n", encoding="utf-8")
    other = commit(repo, "AI-assisted with no AI review", G1)
    first = cli(repo, "correct", other, "-g", "G1", "--assisted-by", "GPT Sol")
    second = cli(repo, "correct", other, "-a", "A2", "--ai-reviewed-by",
                 "GPT Sol, https://example.test/review", "--findings", "none")
    print("R5b G correction then A2 by that model (expect 0, 2):", detail(first), detail(second))
    print("   ", report(repo, "g.txt"))


def malformed_message(repo):
    init(repo)
    (repo / "f.txt").write_text("one\n", encoding="utf-8")
    commit(repo, "Start")
    git(repo, "commit", "-q", "--allow-empty", "--cleanup=verbatim", "-F", "-",
        input=b"Legacy import\n\nRaw byte: \xff\n")
    # git commit recodes bad UTF-8 in the message by default. Rewrite the object
    # directly to model a commit imported without an encoding header.
    raw = run(["git", "cat-file", "commit", "HEAD"], repo, check=True).stdout
    raw = raw.split(b"\n\n", 1)[0] + b"\n\nLegacy import\n\nRaw byte: \xff\n"
    sha = git(repo, "hash-object", "-t", "commit", "-w", "--stdin", input=raw)
    git(repo, "update-ref", "refs/heads/main", sha)
    result = cli(repo, "correct", sha, "-g", "G0")
    print("R6 Correct a commit with legacy bytes in prose (expect 0):", detail(result))


def ignored_record(repo):
    init(repo)
    (repo / "f.txt").write_text("one\n", encoding="utf-8")
    (repo / ".gitignore").write_text("reviews/local.toml\n", encoding="utf-8")
    owner = commit(repo, "Add file")
    result = cli(repo, "attest", "--commit", owner, "-a", "A1", "--ai-reviewed-by",
                 "New session", "--findings", "critical", "--to", "reviews/local.toml")
    print("R7 Attest writes an ignored destination (expect refusal or explicit warning):", detail(result))
    print("   ", report(repo, "f.txt"))
    path = repo / "reviews" / "local.toml"
    path.unlink(missing_ok=True)
    path.symlink_to("missing-target")
    print("R14 Git-ignored dangling symlink in reviews (expect ignored):", report(repo, "f.txt"))


def nested_root(repo):
    init(repo)
    (repo / "SIGNOFF.toml").unlink()
    sub = repo / " sample"
    sub.mkdir()
    (sub / "SIGNOFF.toml").write_text(BASE, encoding="utf-8")
    (sub / "f.txt").write_text("one\n", encoding="utf-8")
    owner = commit(repo, "Add subproject")
    record(sub, owner)
    commit(repo, "Add subproject review")
    print("R8 Tracked record in a subproject whose name starts with a space (expect F3):", report(sub, "f.txt"))


def shallow_commands(repo):
    init(repo)
    (repo / "f.txt").write_text("one\n", encoding="utf-8")
    commit(repo, "Start")
    commit(repo, "Second", G0, "--allow-empty")
    clone = repo.parent / "shallow"
    git(repo, "clone", "-q", "--depth=1", repo.as_uri(), str(clone))
    commands = [
        ("lint",), ("report",), ("badge", "--out", "badge-files"),
        ("badge", "--commits", "--out", "badge-commits"), ("diff", "HEAD"),
        ("gc", "--dry-run"), ("guide", "--role", "review"),
        ("correct", "HEAD", "-g", "G0"),
    ]
    values = [f"{' '.join(args)}={cli(clone, *args).returncode}" for args in commands]
    print("R9 Shallow clone command status (changelog says all 2):", ", ".join(values))


def output_targets(repo):
    init(repo)
    (repo / "f.txt").write_text("one\n", encoding="utf-8")
    commit(repo, "Start")
    with open(os.devnull, "wb") as target:
        # Keep the host's /dev/full read/write behavior out of the atomic file
        # path. This case only redirects the command's diagnostic stream.
        with open("/dev/full", "wb") as full:
            result = subprocess.run([TOOL, "lint", "--declare-from", "absent.md"], cwd=repo,
                                    stdout=target, stderr=full, timeout=30)
    print("R10 Failed stderr write on error path (expect 2):", result.returncode)
    unusual = repo / "bad\udcff.txt"
    unusual.write_text("one\n", encoding="utf-8")
    commit(repo, "Add file with legacy name")
    result = cli(repo, "report", "--html", "report.html")
    print("R11 HTML report with legacy filename (expect rendered report):", detail(result))
    out = repo / "badge-out"
    out.mkdir()
    pipe = out / "aisignoff-findings.json"
    os.mkfifo(pipe)
    reader = os.open(pipe, os.O_RDONLY | os.O_NONBLOCK)
    try:
        result = cli(repo, "badge", "--out", str(out))
        consumed = os.read(reader, 4096)
    finally:
        os.close(reader)
    print("R15 Findings badge aimed at a FIFO with a reader:",
          f"exit {result.returncode}, FIFO remains={stat.S_ISFIFO(pipe.stat().st_mode)}, bytes read={len(consumed)}")


def json_doc(repo):
    init(repo)
    (repo / "f.txt").write_text("one\n", encoding="utf-8")
    commit(repo, "Start")
    git(repo, "switch", "-qc", "topic")
    (repo / "f.txt").write_text("two\n", encoding="utf-8")
    commit(repo, "Edit")
    description = G0.replace("AI-Review: A0", "AI-Review: A1")
    (repo / "reviews").mkdir()
    body = repo / "reviews" / "body.md"
    body.write_text(description + "\nAI-Reviewed-by: New session\nAI-Review-Findings: **Minor.**\n",
                    encoding="utf-8")
    result = cli(repo, "report", "--json", "--declare-from", str(body))
    print("R16 Findings in the pull_request JSON object:",
          repr(json.loads(result.stdout)["pull_request"]["AI-Review-Findings"]))


with tempfile.TemporaryDirectory(prefix="aisignoff-v026-review-", dir="/tmp") as directory:
    parent = Path(directory)
    print(cli(parent, "--version").stdout.decode().strip())
    for probe in (inline_attestation, merge_writer, reused_binary_name, bot_review, model_names, successive_corrections,
                  malformed_message, ignored_record, nested_root, shallow_commands, output_targets, json_doc):
        probe(parent / probe.__name__)
