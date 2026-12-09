#!/bin/bash
# Options the reference's tables place differently from the parser
AIS=/workspace/python/aisignoff/.venv/bin/aisignoff
R=/tmp/contract-review/T-20261209-5/repos/refgaps; rm -rf $R; mkdir -p $R; cd $R; git init -q -b main
echo "--- init -a/--ai-reviewed-by/--findings (Level options table: -a 'Taken by: attest, diff; annotate without [history]'):"
$AIS init -g G1 --assisted-by "X 1 (Y)" -H H1 --reviewed-by Jane -a A1 --ai-reviewed-by "Z 2 (W), new session" --findings none --no-agents-md; echo "exit $?"; grep -E "^AI-Review" SIGNOFF.toml
echo "--- template --model (the template section of commands.md documents --model):"
mkdir -p .github; printf 'version = 1\ninherit = false\n[[model]]\nname = "A"\ntier = 1\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n' > .github/aisignoff-gate.toml
$AIS template --model "A" >/dev/null; echo "exit $?"
