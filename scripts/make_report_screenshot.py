#!/usr/bin/env python3
"""Make docs/assets/folder-report.png, the picture of the HTML folder report in docs/report.md.

Builds a small synthetic repository, "example/research-code" (64 files, about 13,000 lines, history mode), in a
temporary folder, writes its report with `aisignoff report --html`, and takes a screenshot with headless Chromium.
The view is the one the docs describe: the folder src/, axis Human review, folder colour Weakest link, size by
Files. The picture shows the version of aisignoff and the date, so run it for a release (docs/development.md).

    .venv/bin/python scripts/make_report_screenshot.py [--out PNG] [--chromium PATH] [--keep]

It needs git, Chromium (/usr/bin/chromium by default) and the aisignoff of this checkout (run it with the
project's Python). It is not run in CI and adds no dependency: the report keeps its view in the URL's hash, so
Chromium's own --screenshot takes it without a browser driver.
"""

import argparse
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TITLE = "example/research-code"
WIDTH, HEIGHT, SCALE = 1280, 860, 1.5625   # CSS pixels and scale: a 2000 x 1344 picture
PERSON = "Dana Reviewer"
MODEL = "Claude Opus 5 (Anthropic) [effort=high]"
REVIEWER = "GPT Sol 6 (OpenAI) [effort=high]"

# the files of the first commit: (folder, number of files, file suffix, mean lines per file)
LEGACY = [("docs", 6, ".md", 130), ("scripts", 4, ".py", 170), ("src/io", 7, ".py", 235), ("data", 3, ".csv", 530)]


def run(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, check=True, text=True, capture_output=True, **kw)


def environment(home):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GITHUB_", "AISIGNOFF_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(home / "gitconfig"),
               GIT_AUTHOR_NAME="Research Group", GIT_AUTHOR_EMAIL="group@example.org",
               GIT_COMMITTER_NAME="Research Group", GIT_COMMITTER_EMAIL="group@example.org", TZ="UTC",
               AISIGNOFF_NO_CACHE="1")
    (home / "gitconfig").write_text("[init]\n\tdefaultBranch = main\n[commit]\n\tgpgsign = false\n")
    return env


def text(rng, suffix, mean):
    n = max(20, int(rng.gauss(mean, mean / 4)))
    if suffix == ".csv":
        return "t,x,y\n" + "".join(f"{i},{rng.random():.6f},{rng.random():.6f}\n" for i in range(n))
    if suffix == ".md":
        return "".join(f"Line {i} of the notes on the method.\n" for i in range(n))
    return "".join(f"value_{i} = {rng.randint(0, 999)} * {rng.random():.4f}\n" for i in range(n))


def write(repo, rng, folder, count, suffix, mean, start=0):
    paths = []
    for i in range(start, start + count):
        path = Path(folder) / f"{Path(folder).name}_{i:02d}{suffix}"
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text(rng, suffix, mean))
        paths.append(str(path))
    return paths


def commit(repo, env, message, paths):
    run(["git", "add", "--", *paths], repo, env=env)
    run(["git", "commit", "-q", "-m", message], repo, env=env)
    return run(["git", "rev-parse", "HEAD"], repo, env=env).stdout.strip()


def declared(subject, gen, human, models=()):
    lines = [subject, "", f"AI-Generation: {gen}", *[f"Assisted-by: {m}" for m in models],
             f"Human-Review: {human}", f"Reviewed-by: {PERSON}"]
    return "\n".join(lines)


def build(repo, env, aisignoff):
    rng = random.Random(20261222)
    repo.mkdir()
    run(["git", "init", "-q"], repo, env=env)
    # the history before aisignoff: declared by the annotation that init writes
    paths = ["README.md", "pyproject.toml", "LICENSE"]
    for p in paths:
        (repo / p).write_text(text(rng, ".md", 40))
    for folder, count, suffix, mean in LEGACY:
        paths += write(repo, rng, folder, count, suffix, mean)
    commit(repo, env, "Initial import of the research code", paths)
    run([aisignoff, "init", "-g", "G0", "-H", "H1", "--reviewed-by", PERSON, "--history", "--no-agents-md"],
        repo, env=env)
    commit(repo, env, "Track the AI use with aisignoff", ["."])

    # a person writes most of the core, an AI agent one module, with a careful review of it
    core = write(repo, rng, "src/core", 11, ".py", 230)
    commit(repo, env, declared("Add the solver core", "G0", "H2"), core)
    agent = write(repo, rng, "src/core", 1, ".py", 230, start=11)
    c_agent = commit(repo, env, declared("Add the adaptive step control", "G3", "H3", [MODEL]), agent)

    # the models: written with an agent, reviewed by a person
    models = write(repo, rng, "src/models", 12, ".py", 245)
    c_models = commit(repo, env, declared("Add the material models", "G3", "H2", [MODEL]), models)
    tweak = write(repo, rng, "src/models", 1, ".py", 245, start=12)
    commit(repo, env, declared("Add the damage model", "G2", "H1", [MODEL]), tweak)
    # one commit whose declaration is invalid: no Reviewed-by
    broken = write(repo, rng, "src/models", 1, ".py", 245, start=13)
    commit(repo, env, "Fit the parameters\n\nAI-Generation: G3\nAssisted-by: " + MODEL + "\nHuman-Review: H1", broken)

    tests = write(repo, rng, "tests", 14, ".py", 175)
    c_tests = commit(repo, env, declared("Add the tests", "G2", "H1", [MODEL]), tests)

    # independent AI reviews, recorded in the review folder
    for rev, level, report in ((c_models, "A2", "https://example.org/reviews/models.md"),
                               (c_agent, "A3", "https://example.org/reviews/step-control.md"),
                               (c_tests, "A1", None)):
        cmd = [aisignoff, "attest", "--commit", rev, "-a", level, "--ai-reviewed-by", REVIEWER, "--findings", "none"]
        run(cmd + (["--report", report] if report else []), repo, env=env)
    commit(repo, env, "Record the AI reviews", ["."])


def screenshot(html, out, chromium, home):
    view = "path=src&axis=Human-Review&mode=weakest&weight=files"
    with tempfile.TemporaryDirectory(prefix="chromium-", dir=home) as profile:
        cmd = [chromium, "--headless", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
               "--hide-scrollbars", f"--user-data-dir={profile}", f"--window-size={WIDTH},{HEIGHT}",
               f"--force-device-scale-factor={SCALE}", "--virtual-time-budget=5000",
               f"--screenshot={out}", f"{html.as_uri()}#{view}"]
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "assets" / "folder-report.png")
    parser.add_argument("--chromium", default="/usr/bin/chromium")
    parser.add_argument("--keep", action="store_true", help="keep the temporary folder and print it")
    args = parser.parse_args()
    aisignoff = shutil.which("aisignoff", path=str(Path(sys.executable).parent)) or "aisignoff"
    temp = Path(tempfile.mkdtemp(prefix="report-screenshot-"))
    try:
        home = temp / "home"
        home.mkdir()
        env = environment(home)
        repo = temp / "research-code"
        build(repo, env, aisignoff)
        html = temp / "report.html"
        result = subprocess.run([aisignoff, "report", "--html", str(html), "--title", TITLE], cwd=repo, env=env,
                                text=True, capture_output=True)
        if result.returncode not in (0, 1) or not html.exists():   # 1: the one invalid declaration
            sys.exit(f"aisignoff report failed:\n{result.stdout}{result.stderr}")
        if str(temp) in html.read_text(encoding="utf-8"):
            sys.exit("the report names the temporary folder")
        screenshot(html, args.out.resolve(), args.chromium, home)
        print(f"wrote {args.out}")
    finally:
        if args.keep:
            print(f"kept {temp}")
        else:
            shutil.rmtree(temp)


if __name__ == "__main__":
    main()
