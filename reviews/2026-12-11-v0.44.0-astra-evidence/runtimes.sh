#!/bin/bash
source "$(dirname "$0")/common.sh"
newrepo
echo red > f
commit setup
"$A" attest f -a A1 --findings major --ai-reviewed-by "GPT Sol 6 (OpenAI), new session" --to reviews/r.toml
# The same reviewer name with an escaped space (TOML 1.1).
sed -i 's/GPT Sol/GPT\\x20Sol/' reviews/r.toml
commit recorded
grep AI-Reviewed-by reviews/r.toml
git --version
"$(dirname "$A")/python" -V
"$A" --version
lint
parts
# Run the very same entry point with the system CPython and the editable install's metadata.
export PYTHONPATH="/workspace/python/aisignoff/src:/workspace/python/aisignoff/.venv/lib/python3.15/site-packages"
python3 -V
python3 "$A" --version
rc=0
python3 "$A" lint || rc=$?
echo "lint=$rc"
