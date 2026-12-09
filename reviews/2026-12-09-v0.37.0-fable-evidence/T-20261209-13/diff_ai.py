"""diff's -a / --ai-reviewed-by: what they can declare in each mode (commands.md 'Level options')."""
from mk import *
for mode, cfg in (("static", SIGNOFF_S), ("history", SIGNOFF_H)):
    r = Repo("da_" + mode); r.write("SIGNOFF.toml", cfg); r.write("f.py", "a\n"); r.commit("init" + decl()); r.write("f.py", "a\nb\n")
    for a in (["-g", "G1", "--assisted-by", "M", "-H", "H1", "--reviewed-by", "J", "-a", "A0"],
              ["-g", "G1", "--assisted-by", "M", "-H", "H1", "--reviewed-by", "J", "-a", "A2", "--ai-reviewed-by", "GPT Sol 6 (OpenAI), reviews/r.md"],
              ["-g", "G1", "--assisted-by", "M", "-H", "H1", "--reviewed-by", "J", "-a", "A2", "--ai-reviewed-by", "X", "--findings", "none"]):
        c, o, e = r.ais("diff", "HEAD", "--json", *a)
        if o.startswith("{"):
            j = json.loads(o); print(f"[{mode}] exit {c} diff {' '.join(a[8:])}: added {json.dumps(j['total']['levels_added'])}; problems: {[p[:150] for p in j['problems']]}")
        else: print(f"[{mode}] exit {c} diff {' '.join(a[8:])}: {e.strip().splitlines()[-1][:200]}")
