#!/bin/bash
source "$(dirname "$0")/common.sh"
cd "$S"
R=/workspace/python/aisignoff
export PATH="$R/.venv/bin:$PATH"
"$R/.venv/bin/python" "$R/scripts/corpus_manifest.py" --check
echo manifest-ok
for file in "$R"/tests/test_review_044*.py; do
 "$R/.venv/bin/pytest" -p no:cacheprovider --basetemp="$(mktemp -d "$S/test.XXXXXX")/run" -q "$file"
done
"$R/.venv/bin/pytest" -p no:cacheprovider --basetemp="$(mktemp -d "$S/test.XXXXXX")/run" -q "$R/tests/test_conformance.py" -k '47- or 76- or 79- or 81- or 82- or 84- or 85- or 86- or 87- or manifest'
