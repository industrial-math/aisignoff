"""Spot checks of the grammar of 4.3 on landed messages. The annotation is G0 H0 (Jane): a message that declares nothing shows it."""
from lib import *
import json
N = "Assisted-by: M (V)\nReviewed-by: Bob\n"
cases = {
 "plain": "AI-Generation: G1\nHuman-Review: H2\n" + N,
 "no space after colon": "AI-Generation:G1\nHuman-Review:H2\n" + N,
 "tab after colon": "AI-Generation:\tG1\nHuman-Review:\tH2\n" + N,
 "space before key": " AI-Generation: G1\n Human-Review: H2\n" + N,
 "space before colon": "AI-Generation : G1\nHuman-Review : H2\n" + N,
 "lower-case keys": "ai-generation: G1\nhuman-review: H2\n" + N,
 "lower-case level": "AI-Generation: g1\nHuman-Review: H2\n" + N,
 "CRLF": ("AI-Generation: G1\nHuman-Review: H2\n" + N).replace("\n", "\r\n"),
 "lone CR": "AI-Generation: G1\rHuman-Review: H2\n" + N,
 "trailing NBSP": "AI-Generation: G1 \nHuman-Review: H2\n" + N,
 "trailing form feed": "AI-Generation: G1\f\nHuman-Review: H2\n" + N,
 "after a comment": "<!-- c -->AI-Generation: G1\nHuman-Review: H2\n" + N,
 "in a fence": "```\nAI-Generation: G1\nHuman-Review: H2\n```\n" + N,
 "four spaces": "    AI-Generation: G1\nHuman-Review: H2\n" + N,
 "empty next to level": "Human-Review:\nAI-Generation: G1\nHuman-Review: H2\n" + N,
 "same twice": "AI-Generation: G1\nAI-Generation: G1\nHuman-Review: H2\n" + N,
 "different twice": "AI-Generation: G1\nAI-Generation: G2\nHuman-Review: H2\n" + N,
 "only generation": "AI-Generation: G1\nAssisted-by: M (V)\n",
 "AI review line": "AI-Generation: G1\nHuman-Review: H2\nAI-Review: A3\nAI-Reviewed-by: X\nAI-Review-Findings: none\n" + N,
 "boxes": "- [x] **G1** x\n- [x] **M** (V)\n- [ ] **H3** z\n- [x] **H2** y\n- [x] **A3** q\n",
 "boxes + star, 3 spaces": "   * [X] **G1** x\n   * [x] **M** (V)\n   * [x] **H2** y\n",
 "plus is no box": "+ [x] **G1** x\n+ [x] **M** (V)\n+ [x] **H2** y\n",
 "two G boxes": "- [x] **G1** x\n- [x] **G2** x\n- [x] **M** (V)\n- [x] **H2** y\n",
 "boxes + equal lines": "- [x] **G1** x\n- [x] **M** (V)\n- [x] **H2** y\n\nAI-Generation: G1\nAssisted-by: M (V)\n",
 "boxes + other level line": "- [x] **G1** x\n- [x] **M** (V)\n- [x] **H2** y\n\nAI-Generation: G2\nAssisted-by: M (V)\n",
 "boxes + names line only": "- [x] **G1** x\n- [x] **M** (V)\n- [x] **H2** y\n\nReviewed-by: Bob\n",
}
for name, body in cases.items():
    r = Repo("f5"); r.write({"f.py": ["a"]})
    r.git("add", "-A"); r.git("commit", "-q", "-m", "subject\n\n" + body)
    code, out = r.cli("report", "--json"); f = json.loads(out)["files"][0]; p = (f.get("parts") or [f])[0]
    print(f"{name:26} {p['AI-Generation'] or '--'} {p['Human-Review'] or '--'} {p['AI-Review'] or '--'} by {p.get('Reviewed-by')} / {p.get('Assisted-by')} lint {r.cli('lint')[0]} {[e[:70] for e in p.get('errors', [])][:2]}")
