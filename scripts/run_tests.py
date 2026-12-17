"""Run the test suite in several pytest processes at once, one per CPU (at most 4 by default):

    python scripts/run_tests.py [--jobs N] [pytest arguments]

Each process runs its part of the tests (--part K/N, tests/conftest.py). The output of each part is printed when all
have ended, and the exit code is 1 if any part failed. The tests spend their time in git processes they wait for, so
this takes a fraction of the time of one pytest run. It needs no pytest plugin."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the tests in parallel pytest processes.")
    parser.add_argument("--jobs", type=int, default=min(4, len(os.sched_getaffinity(0))), help="number of processes")
    args, rest = parser.parse_known_args()
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")
    with tempfile.TemporaryDirectory() as tmp:
        runs = []
        for k in range(1, args.jobs + 1):
            log = Path(tmp) / f"part-{k}.txt"
            with log.open("wb") as out:
                # no cache provider: the processes would write the same .pytest_cache
                runs.append((k, log, subprocess.Popen(
                    [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--part", f"{k}/{args.jobs}", *rest],
                    cwd=ROOT, stdout=out, stderr=subprocess.STDOUT)))
        failed = []
        for k, log, process in runs:
            code = process.wait()
            print(f"== part {k}/{args.jobs}: exit code {code}", flush=True)
            sys.stdout.buffer.write(log.read_bytes())
            sys.stdout.buffer.flush()
            if code:
                failed.append(k)
    if failed:
        print(f"failed: part {', '.join(map(str, failed))} of {args.jobs}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
