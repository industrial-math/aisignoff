#!/bin/bash
# 4.4.2: record files: keys, version, symlinks, subfolders, case, encodings
. /tmp/contract-review/T-20261209-3/lib.sh
R=$S/r_rec; newrepo $R; printf 'one\ntwo\n' > $R/a.txt
printf '%s' "$HIST_TOML" > $R/SIGNOFF.toml
commit $R "init

$DECL"
H=$(git -C $R rev-parse HEAD); B=$(git -C $R rev-parse HEAD:a.txt)
mkdir -p $R/reviews
rec() { printf '%s\n' "$1" > $R/reviews/r.toml; echo "== $2"; run --root $R lint; }
E="[[attestations]]
commit = \"$H\"
AI-Review = \"A1\"
AI-Reviewed-by = \"M\"
AI-Review-Findings = \"none\""
for v in 'version = 1' 'version = 2' 'version = 0' 'version = "1"' 'version = 1.0' 'version = true'; do rec "$v
$E" "$v"; done
rec "[[attestations]]
commit = \"$H\"
AI-Review = \"A1\"" "no AI-Reviewed-by"
rec "[[attestations]]
commit = \"$H\"
AI-Reviewed-by = \"M\"" "no AI-Review"
rec "[[attestations]]
commit = \"$H\"
blob = \"$B\"
path = \"a.txt\"
AI-Review = \"A1\"
AI-Reviewed-by = \"M\"
AI-Review-Findings = \"none\"" "blob and commit"
rec "[[attestations]]
commit = \"$H\"
path = \"a.txt\"
AI-Review = \"A1\"
AI-Reviewed-by = \"M\"
AI-Review-Findings = \"none\"" "commit with path"
rec "[[attestations]]
path = \"a.txt\"
AI-Review = \"A1\"
AI-Reviewed-by = \"M\"" "path only"
rec "[[attestations]]
blob = \"$B\"
AI-Review = \"A1\"
AI-Reviewed-by = \"M\"" "blob without path"
rec "[[attestations]]
commit = \"$H\"
AI-Review = \"A1\"
AI-Reviewed-by = \"M\"
Human-Review = \"H2\"
Reviewed-by = \"T\"" "with Human-Review"
rec "" "empty record file"
rec "version = 1" "version only"
rec "$E
[[commits]]
commit = \"$H\"
Human-Review = \"H2\"" "with [[commits]]"
rec "$E" "valid, pending, with findings"
rec "[[attestations]]
commit = \"$H\"
AI-Review = \"A1\"
AI-Reviewed-by = \"M\"" "valid, pending (not landed), no findings"
rm $R/reviews/r.toml
echo "== BOM"; printf '\xef\xbb\xbf%s\n' "$E" > $R/reviews/r.toml; run --root $R lint
echo "== non-UTF-8 in a comment"; printf '# caf\xe9\n%s\n' "$E" > $R/reviews/r.toml; run --root $R lint
echo "== UTF-16"; printf '%s\n' "$E" | iconv -t UTF-16 > $R/reviews/r.toml; run --root $R lint
rm $R/reviews/r.toml
echo "== subfolder record (invalid)"; mkdir -p $R/reviews/sub; printf 'garbage\n' > $R/reviews/sub/x.toml; run --root $R lint
echo "== subfolder record (valid)"; printf '%s\n' "$E" > $R/reviews/sub/x.toml; run --root $R lint; rm -r $R/reviews/sub
echo "== .TOML upper case (invalid content)"; printf 'garbage\n' > $R/reviews/X.TOML; run --root $R lint; rm $R/reviews/X.TOML
echo "== ignored record (invalid)"; printf 'garbage\n' > $R/reviews/ign.toml; echo 'reviews/ign.toml' > $R/.gitignore; run --root $R lint
echo "== ignored but tracked record (invalid)"; git -C $R add -f reviews/ign.toml; run --root $R lint; git -C $R rm -q --cached reviews/ign.toml; rm $R/reviews/ign.toml $R/.gitignore
echo "== record file is a symlink"; printf '%s\n' "$E" > $R/elsewhere.txt; ln -s ../elsewhere.txt $R/reviews/l.toml; run --root $R lint; rm $R/reviews/l.toml $R/elsewhere.txt
echo "== dangling symlink record"; ln -s nowhere $R/reviews/d.toml; run --root $R lint; rm $R/reviews/d.toml
echo "== folder is a symlink"; mv $R/reviews $R/real; ln -s real $R/reviews; run --root $R lint; rm $R/reviews; mv $R/real $R/reviews
echo "== symlink above the folder"; mkdir -p $R/realdocs/reviews; ln -s realdocs $R/docs; printf '%s\n[review]\ndir = "docs/reviews"\n' "$HIST_TOML" > $R/SIGNOFF.toml; run --root $R lint
echo "== the folder is a symlink to a dir inside the repo, static mode"; printf 'version = 4\n[[annotations]]\npath="**"\nAI-Generation="G0"\nHuman-Review="H1"\nReviewed-by="T"\nAI-Review="A0"\n[review]\ndir="docs/reviews"\n' > $R/SIGNOFF.toml; run --root $R lint
rm $R/docs; rm -r $R/realdocs
echo "== record file that is a directory named x.toml"; printf '%s' "$HIST_TOML" > $R/SIGNOFF.toml; mkdir -p $R/reviews/dir.toml; echo hi > $R/reviews/dir.toml/f; run --root $R lint; rm -r $R/reviews/dir.toml
echo "== unreadable record file (chmod 000)"; printf '%s\n' "$E" > $R/reviews/u.toml; chmod 000 $R/reviews/u.toml; run --root $R lint; chmod 644 $R/reviews/u.toml; rm $R/reviews/u.toml
