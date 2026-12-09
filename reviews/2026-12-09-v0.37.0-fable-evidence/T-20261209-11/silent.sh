#!/bin/bash
# Inputs on which contract 4.3 / 4.4 / 5.5 are silent, and what 0.37.0 does with them.
. /tmp/v037-review/T-20261209-11/lib.sh
try(){ new s1; printf 'x\n' > x.py; c "$(printf 'X\n\n%b' "$2")"; printf '%-62s' "$1"; $A report --json | python3 -c 'import json,sys
d=json.load(sys.stdin); f=[f for f in d["files"] if f["path"]=="x.py"][0]; print(f["AI-Generation"], f["Human-Review"], f["Reviewed-by"], "| errors:", len(f["errors"]), "| source:", f["source"][:40])'; }
try 'level + trailing spaces "G3  "'            'AI-Generation: G3  \nAssisted-by: M\nHuman-Review: H1\nReviewed-by: Jane'
try 'level + trailing tab'                      'AI-Generation: G3\t\nAssisted-by: M\nHuman-Review: H1\nReviewed-by: Jane'
try 'level + comment "G3 <!-- c -->"'           'AI-Generation: G3 <!-- c -->\nAssisted-by: M\nHuman-Review: H1\nReviewed-by: Jane'
try 'tab after the colon'                       'AI-Generation:\tG3\nAssisted-by: M\nHuman-Review:\tH1\nReviewed-by: Jane'
try 'three spaces after the colon'              'AI-Generation:   G3\nAssisted-by: M\nHuman-Review:   H1\nReviewed-by: Jane'
try 'no-break space after the level'            'AI-Generation: G3\xc2\xa0\nAssisted-by: M\nHuman-Review: H1\nReviewed-by: Jane'
try 'form feed after the level'                 'AI-Generation: G3\f\nAssisted-by: M\nHuman-Review: H1\nReviewed-by: Jane'
try 'level + text "G3 (mostly)"'                'AI-Generation: G3 (mostly)\nAssisted-by: M\nHuman-Review: H1\nReviewed-by: Jane'
try 'name line of spaces only "Reviewed-by:   "' 'AI-Generation: G0\nHuman-Review: H1\nReviewed-by:   '
try 'names differing in case/space count once?'  'AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\nReviewed-by: jane\nReviewed-by: Jane '
