#!/bin/bash
[[ "$(pwd -P)" == /tmp/v0451-review/T-20261212-1 && "$(dirname "$(realpath "$0")")" == "$(pwd -P)" ]] || exit 99
set -eu
project=/workspace/python/aisignoff
export PYTHON_CPU_COUNT=2 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$PWD" PATH="$project/.venv/bin:$PATH"
"$project/.venv/bin/python" "$project/scripts/corpus_manifest.py" --check
for f in "$project"/tests/test_review_045*.py "$project"/tests/test_conformance.py; do
  opts=()
  if [[ $f == *test_conformance.py ]]; then
    opts=(-k "88- or 89- or 90- or 82- or 84- or 85- or 86- or 87- or 79- or 81- or manifest or covers_section")
  fi
  echo "$f"
  "$project/.venv/bin/pytest" -p no:cacheprovider --basetemp="$(mktemp -d "$PWD"/selected.XXXXXXXX)" -q "$f" "${opts[@]}"
done
