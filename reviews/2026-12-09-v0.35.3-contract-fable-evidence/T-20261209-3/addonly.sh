#!/bin/bash
# 4.4.3: the add-only check before the merge
. /tmp/contract-review/T-20261209-3/lib.sh
R=$S/r_add; newrepo $R; printf 'one\ntwo\n' > $R/a.txt; echo old > $R/b.txt
printf '%s' "$HIST_TOML" > $R/SIGNOFF.toml
commit $R "init

$DECL"
C1=$(git -C $R rev-parse HEAD)
echo new > $R/b.txt; commit $R "rewrite b

$DECL"
mkdir -p $R/reviews
rec() { printf '[[attestations]]\ncommit = "%s"\npath = "%s"\nAI-Review = "A1"\nAI-Reviewed-by = "M"\nAI-Review-Findings = "%s"\n' "$1" "$2" "$3"; }
rec $C1 a.txt minor > $R/reviews/r1.toml
rec $C1 b.txt none > $R/reviews/dead.toml
echo report > $R/reviews/report.md
commit $R "reviews"
printf 'garbage =\n' > $R/reviews/bad.toml; commit $R "bad record landed"
echo "== main with bad.toml (stops every command)"; run --root $R lint
git -C $R rm -q reviews/bad.toml; commit $R "rm bad"
printf '# caf\xe9\n' > $R/reviews/latin1.toml; rec $C1 a.txt none >> $R/reviews/latin1.toml; commit $R "latin1 record landed"
echo "== main with a non-UTF-8 record covering lines"; run --root $R lint
printf '%s\n' "$DECL" > $S/desc.md
pr() {  # pr NAME SETUP... : branch from main, apply setup, commit, check
  git -C $R switch -q main; git -C $R switch -qc "$1"; eval "$2"; git -C $R add -A; git -C $R commit -qm "$1" >/dev/null
  echo "== PR: $1"; run --root $R lint --declare-from $S/desc.md --author Tester --base main $3
}
pr del-latin1 'git -C $R rm -q reviews/latin1.toml'
git -C $R switch -q main; git -C $R rm -q reviews/latin1.toml; commit $R "rm latin1"
echo "== main clean"; run --root $R lint
pr modify 'echo "# note" >> $R/reviews/r1.toml'
pr delete 'git -C $R rm -q reviews/r1.toml'
pr rename 'git -C $R mv reviews/r1.toml reviews/r1b.toml'
pr copy 'cp $R/reviews/r1.toml $R/reviews/r1c.toml'
pr delete-dead 'git -C $R rm -q reviews/dead.toml'
pr rename-dead 'git -C $R mv reviews/dead.toml reviews/dead2.toml'
pr modify-report 'echo more >> $R/reviews/report.md'
pr move-folder 'git -C $R mv reviews docs-reviews; printf "%s\n[review]\ndir = \"docs-reviews\"\n" "$HIST_TOML" > $R/SIGNOFF.toml'
pr move-folder-allowed 'git -C $R mv reviews docs-reviews; printf "%s\n[review]\ndir = \"docs-reviews\"\n" "$HIST_TOML" > $R/SIGNOFF.toml' --allow-protected-change
pr move-and-edit 'git -C $R mv reviews docs-reviews; echo "# x" >> $R/docs-reviews/r1.toml; printf "%s\n[review]\ndir = \"docs-reviews\"\n" "$HIST_TOML" > $R/SIGNOFF.toml' --allow-protected-change
pr move-and-rename 'git -C $R mv reviews docs-reviews; git -C $R mv docs-reviews/r1.toml docs-reviews/zz.toml; printf "%s\n[review]\ndir = \"docs-reviews\"\n" "$HIST_TOML" > $R/SIGNOFF.toml' --allow-protected-change
pr add-record-and-code "rec $C1 a.txt none > \$R/reviews/r2.toml; echo three >> \$R/a.txt"
pr add-record-only "rec $C1 a.txt none > \$R/reviews/r3.toml"
pr add-record-and-signoff "rec $C1 a.txt none > \$R/reviews/r4.toml; printf '%s\nexclude = []\n' \"\$HIST_TOML\" > /dev/null; printf 'version = 4\n# comment\n' > /dev/null; sed -i 's/^version = 4/version = 4 # c/' \$R/SIGNOFF.toml"
pr subfolder-modify 'mkdir -p $R/reviews/ev; echo x > $R/reviews/ev/t.py'
git -C $R switch -q main; mkdir -p $R/reviews/ev; echo x > $R/reviews/ev/t.py; commit $R ev
pr subfolder-edit 'echo y >> $R/reviews/ev/t.py'
pr typechange 'rm $R/reviews/report.md; ln -s ../a.txt $R/reviews/report.md'
