#!/usr/bin/env python3
"""Probe of the grammar of docs/contract.md 4.3 as read from a pull request description
(`aisignoff report --json --declare-from FILE`). Usage: probe_description.py /path/to/aisignoff

Each case prints: name | input summary | expected (per the docs) | observed | OK/MISMATCH.
Expected values are a subset of: G, H, A (levels; None = axis not declared), asb (Assisted-by list),
rb (Reviewed-by), arb (AI-Reviewed-by), F (findings), err (substring that must appear in an error),
noerr (no error at all), noerr_like (substring that must NOT appear in any error).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AIS = sys.argv[1]
BASE = Path(__file__).resolve().parent / "work-description"
ENV = dict(os.environ, AISIGNOFF_NO_CACHE="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")


def git(repo, *a):
    subprocess.run(["git", "-C", str(repo), *a], check=True, env=ENV, capture_output=True)


def make_repo(name, version):
    repo = BASE / name
    repo.mkdir(parents=True)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Jane Doe")
    git(repo, "config", "user.email", "jane@example.org")
    (repo / "SIGNOFF.toml").write_text(
        f'version = {version}\n\n[history]\nenabled = true\n\n[[annotations]]\npath = "**"\n'
        'AI-Generation = "G0"\nHuman-Review = "H1"\nReviewed-by = "Jane"\nAI-Review = "A0"\n')
    (repo / "a.py").write_text("x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "init")
    (repo / "new.py").write_text("y = 2\n")  # untracked: what the description declares
    return repo


shutil.rmtree(BASE, ignore_errors=True)
REPOS = {4: make_repo("v4", 4), 3: make_repo("v3", 3)}
DESC = BASE / "desc"
DESC.mkdir()


def run(text, author=None, version=4, newline="\n"):
    p = DESC / "d.md"
    p.write_bytes(text.replace("\n", newline).encode("utf-8"))
    cmd = [AIS, "report", "--json", "--declare-from", str(p)]
    if author:
        cmd += ["--author", author]
    r = subprocess.run(cmd, cwd=REPOS[version], env=ENV, capture_output=True, text=True)
    try:
        pr = json.loads(r.stdout)["pull_request"]
    except Exception:
        return {"crash": (r.stdout + r.stderr)[-300:]}
    return {"G": pr.get("AI-Generation"), "H": pr.get("Human-Review"), "A": pr.get("AI-Review"),
            "asb": pr.get("Assisted-by"), "rb": pr.get("Reviewed-by"), "arb": pr.get("AI-Reviewed-by"),
            "F": pr.get("AI-Review-Findings"), "errors": pr.get("errors", [])}


def check(exp, obs):
    if "crash" in obs:
        return False
    for k, v in exp.items():
        if k == "err":
            if not any(v in e for e in obs["errors"]):
                return False
        elif k == "noerr":
            if obs["errors"]:
                return False
        elif k == "noerr_like":
            if any(v in e for e in obs["errors"]):
                return False
        elif obs.get(k) != v:
            return False
    return True


def short(obs):
    if "crash" in obs:
        return "CRASH " + obs["crash"]
    s = f"{obs['G']} {obs['H']} {obs['A']} asb={obs['asb']} rb={obs['rb']} arb={obs['arb']} F={obs['F']!r}"
    if obs["errors"]:
        s += " errors=" + json.dumps([e.replace("the pull request description", "PR")[:110] for e in obs["errors"]])
    return s


# ------------------------------------------------------------------ building blocks
OPUS = "Claude Opus 5.5 (Anthropic)"
LINK = "https://example.org/review.md"


def keys(g="G3", h="H1", a="A1", asb=OPUS, rb="Jane Doe", arb=f"{OPUS}, new session", f="none", extra=""):
    lines = []
    for k, v in (("AI-Generation", g), ("Assisted-by", asb), ("Human-Review", h), ("Reviewed-by", rb),
                 ("AI-Review", a), ("AI-Reviewed-by", arb), ("AI-Review-Findings", f)):
        if v is not None:
            lines.append(f"{k}: {v}".rstrip() if v == "" else f"{k}: {v}")
    return "Some text about the change.\n\n" + "\n".join(lines) + "\n" + extra


def a2(reviewer, asb=OPUS, level="A2"):
    return keys(a=level, asb=asb, arb=reviewer)


def box(t, label, text=""):
    return f"- [{'x' if t else ' '}] **{label}**" + (f" {text}" if text else "")


def template(g="G3", models=("Claude Opus",), other="", h="H1", a="A1", a1_text=None, a2_model="", a3_model="",
             findings="none", extra_before="", extra_after=""):
    """The template of docs/history.md, with the given boxes ticked."""
    hs = h if isinstance(h, (list, tuple)) else ([h] if h else [])
    out = ["## AI declaration", ""]
    out += [box(x == g if not isinstance(g, (list, tuple)) else x in g, x, "text") for x in ("G0", "G1", "G2", "G3")]
    out += [box(m in models, m) + (" (Anthropic)" if m.startswith("Claude") else " (OpenAI)")
            for m in ("Claude Opus", "Claude Sonnet", "GPT Sol")]
    out += [box(bool(other), "Other:", other)]
    out += [box(x in hs, x, "text") for x in ("H0", "H1", "H2", "H3")]
    out += [box(a == "A0", "A0", "No independent AI review")]
    out += [box(a == "A1", "A1", a1_text if a1_text is not None else
                "A new AI session, without the generating conversation, checked the final change")]
    out += [box(a == "A2", "A2", "A different, capable model did that check and committed a review report. "
                f"Model and report: {a2_model}".rstrip())]
    out += [box(a == "A3", "A3", "A different, capable model validated it with new evidence, committed with the "
                f"report. Model and report: {a3_model}".rstrip())]
    out += ["", f"AI-Review-Findings: {findings}".rstrip()]
    return extra_before + "\n".join(out) + "\n" + extra_after


CASES = []


def case(name, text, exp, **kw):
    CASES.append((name, text, exp, kw))


K = keys()
VALID = dict(G="G3", H="H1", A="A1", noerr=True)

# ---- key lines: form
case("K01 baseline key lines", K, VALID)
case("K02 CRLF line endings", K, VALID, newline="\r\n")
case("K03 space before colon 'AI-Generation : G3'", K.replace("AI-Generation: G3", "AI-Generation : G3"), dict(G=None))
case("K04 leading space ' AI-Generation: G3'", K.replace("AI-Generation: G3", " AI-Generation: G3"), dict(G=None))
case("K05 leading tab", K.replace("AI-Generation: G3", "\tAI-Generation: G3"), dict(G=None))
case("K06 tab after colon", K.replace("AI-Generation: G3", "AI-Generation:\tG3"), VALID)
case("K07 no space after colon", K.replace("AI-Generation: G3", "AI-Generation:G3"), VALID)
case("K08 key lower case", K.replace("AI-Generation:", "ai-generation:"), VALID)
case("K09 key upper case", K.replace("AI-Generation:", "AI-GENERATION:"), VALID)
case("K10 level lower case g3 -> error", K.replace("G3", "g3"), dict(err="invalid AI-Generation"))
case("K11 level 'todo' lower case -> invalid level error", K.replace("H1", "todo"), dict(err="invalid Human-Review"))
case("K12 level TODO -> TODO error", K.replace("H1", "TODO"), dict(H="TODO", err="still TODO"))
case("K13 empty level 'Human-Review:' -> TODO", K.replace("Human-Review: H1", "Human-Review:"), dict(H="TODO", err="still TODO"))
case("K14 empty level with trailing spaces", K.replace("Human-Review: H1", "Human-Review:   "), dict(H="TODO"))
case("K15 same level twice, same value", K + "AI-Generation: G3\n", VALID)
case("K16 same level twice, different value -> error", K + "AI-Generation: G2\n", dict(err="conflicting"))
case("K17 level empty + filled (TODO vs H1 = different values) -> error?", K + "Human-Review:\n", dict(err="conflicting"))
case("K18 names key repeated -> counts once", K + "Reviewed-by: Jane Doe\n", dict(rb=["Jane Doe"], noerr=True))
case("K19 name with comma is one name", K.replace("Reviewed-by: Jane Doe", "Reviewed-by: Doe, Jane"), dict(rb=["Doe, Jane"], noerr=True))
case("K20 names lines alone declare nothing", "Text\n\nReviewed-by: Jane\nAssisted-by: X\nAI-Reviewed-by: Y\n", dict(G=None, H=None, A=None, noerr=True))
case("K21 other keys ignored", K + "Signed-off-by: Jane\nCo-authored-by: X\nAI-Something: G1\n", VALID)
case("K22 bullet before key -> not a key", K.replace("AI-Generation: G3", "- AI-Generation: G3"), dict(G=None))
case("K23 bold key -> not a key", K.replace("AI-Generation: G3", "**AI-Generation:** G3"), dict(G=None))
case("K24 NBSP after colon (not a space)", K.replace("AI-Generation: G3", "AI-Generation: G3"), dict(G="G3"))
case("K25 NBSP before key -> not a key", K.replace("AI-Generation: G3", " AI-Generation: G3"), dict(G=None))
case("K26 Cyrillic A in key (lookalike) -> other key, ignored", K.replace("AI-Generation: G3", "АI-Generation: G3"), dict(G=None))
case("K27 non-breaking hyphen in key -> other key", K.replace("AI-Generation: G3", "AI‑Generation: G3"), dict(G=None))
case("K28 level followed by text 'G3 (agent)' -> invalid", K.replace("G3", "G3 (agent)"), dict(err="invalid AI-Generation"))
case("K29 trailing inline comment after level", K.replace("AI-Generation: G3", "AI-Generation: G3 <!-- agent -->"), VALID)
case("K30 inline comment before key, no space", K.replace("AI-Generation: G3", "<!-- x -->AI-Generation: G3"), dict(G="G3"))
case("K31 inline comment before key, then space", K.replace("AI-Generation: G3", "<!-- x --> AI-Generation: G3"), dict(G=None))
case("K32 key in backtick code span -> not a key", K.replace("AI-Generation: G3", "`AI-Generation: G3`"), dict(G=None))
case("K33 subject-like first line of description is read (description has no subject)", "AI-Generation: G3\n" + K.replace("AI-Generation: G3\n", ""), VALID)
case("K34 fullwidth colon", K.replace("AI-Generation: G3", "AI-Generation： G3"), dict(G=None))
case("K35 zero-width space in key", K.replace("AI-Generation: G3", "AI-Gener​ation: G3"), dict(G=None))
case("K36 level 'G3.'", K.replace("G3", "G3."), dict(err="invalid AI-Generation"))

# ---- fences and comments
case("C01 keys inside ``` fence ignored", "Text\n\n```\n" + K + "```\n", dict(G=None, H=None, A=None))
case("C02 keys inside ~~~ fence ignored", "Text\n\n~~~\n" + K + "~~~\n", dict(G=None, H=None, A=None))
case("C03 fence ```` closed by ```` ignored", "Text\n\n````\n" + K + "````\n", dict(G=None))
case("C04 fence ```` 'closed' by ``` -> never closed -> doesn't open", "Text\n\n````\n" + K + "```\n", VALID)
case("C05 ``` closed by ```` (longer closer is valid)", "Text\n\n```\n" + K + "````\n", dict(G=None))
case("C06 ~~~ opened, ``` 'closes' -> never closed -> keys count", "Text\n\n~~~\n" + K + "```\n", VALID)
case("C07 indented fence (2 spaces) ignored", "Text\n\n  ```\n" + K + "  ```\n", dict(G=None))
case("C08 indented 4 spaces (CommonMark: indented code, no fence)", "Text\n\n    ```\n" + K + "    ```\n", dict(G=None))
case("C09 unclosed ``` fence before keys -> doesn't open", "Text\n\n```\n" + K, VALID)
case("C10 unclosed comment before keys -> doesn't open", "Text\n<!-- note\n" + K, VALID)
case("C11 multi-line comment around keys ignored", "Text\n<!--\n" + K + "-->\n", dict(G=None))
case("C12 fence with info string ```text", "Text\n\n```text\n" + K + "```\n", dict(G=None))
case("C13 closing fence with trailing text doesn't close", "Text\n\n```\n" + K + "``` x\n", VALID)
case("C14 comment closed, key on rest of line", "<!-- a\nb -->AI-Generation: G3\n" + K.replace("AI-Generation: G3\n", ""), dict(G="G3"))
case("C15 keys after closed fence count", "```\nAI-Generation: G1\n```\n" + K, VALID)
case("C16 unclosed fence after keys doesn't hide them", K + "```\nnot closed\n", VALID)
case("C17 '<!--' inside code span opens no comment", "Use `<!--` in HTML\n" + K, VALID)

# ---- findings line
FK = keys(f=None)
case("F01 bullet '- AI-Review-Findings: minor'", FK + "- AI-Review-Findings: minor\n", dict(F="minor", noerr=True))
case("F02 bold '**AI-Review-Findings:** minor'", FK + "**AI-Review-Findings:** minor\n", dict(F="minor", noerr=True))
case("F03 lower-case key + upper value", FK + "ai-review-findings: MINOR\n", dict(F="minor", noerr=True))
case("F04 indented", FK + "   AI-Review-Findings: none\n", dict(F="none", noerr=True))
case("F05 '+ ' bullet", FK + "+ AI-Review-Findings: minor\n", dict(F="minor", noerr=True))
case("F06 '* ' bullet", FK + "* AI-Review-Findings: minor\n", dict(F="minor", noerr=True))
case("F07 numbered '1. ' (not a bullet) -> not read", FK + "1. AI-Review-Findings: minor\n", dict(err="needs a line"))
case("F08 several lines: minor + major -> major", FK + "AI-Review-Findings: minor\nAI-Review-Findings: major\n", dict(F="major", noerr=True))
case("F09 several lines: none + trivial -> trivial", FK + "AI-Review-Findings: none\n- AI-Review-Findings: trivial\n", dict(F="trivial", noerr=True))
case("F10 invalid value -> error", FK + "AI-Review-Findings: high\n", dict(err="invalid AI-Review-Findings"))
case("F11 invalid + valid -> error", FK + "AI-Review-Findings: minor\nAI-Review-Findings: high\n", dict(err="invalid AI-Review-Findings"))
case("F12 empty with A1 -> missing", FK + "AI-Review-Findings:\n", dict(err="needs a line"))
case("F13 singular 'AI-Review-Finding:' -> not read", FK + "AI-Review-Finding: none\n", dict(err="needs a line"))
case("F14 space before colon (not in the looser form)", FK + "AI-Review-Findings : minor\n", dict(err="needs a line"))
case("F15 value 'Minor.' (not one of the five literally)", FK + "AI-Review-Findings: Minor.\n", dict(err="invalid AI-Review-Findings"))
case("F16 value 'none (see report)' -> invalid", FK + "AI-Review-Findings: none (see report)\n", dict(err="invalid AI-Review-Findings"))
case("F17 'n/a' next to A0 is not read", keys(a="A0", arb=None, f="n/a"), dict(A="A0", noerr=True))
case("F18 blockquote '> AI-Review-Findings: minor' -> not read", FK + "> AI-Review-Findings: minor\n", dict(err="needs a line"))
case("F19 findings line inside a comment -> not read", FK + "<!-- AI-Review-Findings: minor -->\n", dict(err="needs a line"))
case("F20 findings in bold value '**none**'", FK + "AI-Review-Findings: **none**\n", dict(F="none", noerr=True))
case("F21 findings empty + filled -> filled", FK + "AI-Review-Findings:\nAI-Review-Findings: minor\n", dict(F="minor", noerr=True))
case("F22 '_AI-Review-Findings_: minor' emphasis", FK + "_AI-Review-Findings_: minor\n", dict(F="minor", noerr=True))

# ---- model-name comparison (A2 needs a different model)
SAME = dict(err="names only models that wrote it")
DIFF = dict(noerr_like="names only models that wrote it")
case("M01 'claude opus' vs Claude Opus 5.5 (Anthropic) -> same", a2(f"claude opus, {LINK}"), SAME)
case("M02 'Opus 5.5 (Anthropic)' -> same", a2(f"Opus 5.5 (Anthropic), {LINK}"), SAME)
case("M03 'Claude Opus 5.5 Thinking' -> same", a2(f"Claude Opus 5.5 Thinking, {LINK}"), SAME)
case("M04 'claude-opus-5-5' -> same", a2(f"claude-opus-5-5, {LINK}"), SAME)
case("M05 vendor in brackets differs: 'Claude Opus 5.5 (Amazon Bedrock)' -> same (vendor dropped)", a2(f"Claude Opus 5.5 (Amazon Bedrock), {LINK}"), SAME)
case("M06 vendor in brackets differs: 'Claude Opus 5.5 (OpenRouter)' -> same", a2(f"Claude Opus 5.5 (OpenRouter), {LINK}"), SAME)
case("M07 vendor in brackets: 'Claude Opus 5.5 (Google Vertex AI)' -> same", a2(f"Claude Opus 5.5 (Google Vertex AI), {LINK}"), SAME)
case("M08 Assisted vendor odd: asb 'Claude Opus (Acme Cloud)', rev 'Claude Opus' -> same", a2(f"Claude Opus, {LINK}", asb="Claude Opus (Acme Cloud)"), SAME)
case("M09 'Claude Fable' -> different", a2(f"Claude Fable (Anthropic), {LINK}"), DIFF)
case("M10 'GPT-6' wrote, 'GPT 6' reviews -> same", a2(f"GPT 6, {LINK}", asb="GPT-6 (OpenAI)"), SAME)
case("M11 'GPT-6' wrote, 'GPT-5' reviews -> same (versions dropped)", a2(f"GPT-5, {LINK}", asb="GPT-6 (OpenAI)"), SAME)
case("M12 'Opus' wrote, 'Claude Opus Pro' reviews -> different (docstring)", a2(f"Claude Opus Pro, {LINK}", asb="Opus"), DIFF)
case("M13 'Claude Opus' wrote, 'Claude' reviews -> same (family only)", a2(f"Claude, {LINK}", asb="Claude Opus"), SAME)
case("M14 reviewer names only a vendor 'Anthropic' -> ? (no model named)", a2(f"Anthropic, {LINK}"), dict(err="model"))
case("M15 reviewer only a version '5.5'", a2(f"5.5, {LINK}"), dict(err="model"))
case("M16 reviewer with comma in brackets 'Claude Opus 5.5 (Anthropic, via Vertex)'", a2(f"Claude Opus 5.5 (Anthropic, via Vertex), {LINK}"), SAME)
case("M17 Assisted-by with two models on one line, reviewer one of them", a2(f"GPT Sol, {LINK}", asb="Claude Opus (Anthropic), GPT Sol (OpenAI)"), SAME)
case("M18 'Claude Code (Claude Opus 5.5)' -> same", a2(f"Claude Code (Claude Opus 5.5), {LINK}"), SAME)
case("M19 different model 'GPT Sol (OpenAI)' -> different, valid", a2(f"GPT Sol (OpenAI), {LINK}"), dict(A="A2", noerr=True))
case("M20 A3 same model -> error", a2(f"Claude Opus, {LINK}", level="A3"), SAME)
case("M21 empty AI-Reviewed-by with A2 -> needs name", keys(a="A2", arb=""), dict(err="needs AI-Reviewed-by"))
case("M22 Assisted 'Gemini 3 Pro', rev 'Gemini 3 Flash' -> different", a2(f"Gemini 3 Flash, {LINK}", asb="Gemini 3 Pro (Google)"), DIFF)
case("M23 'Claude Opus 5.5 (Anthropic) via AWS Bedrock' (vendor not in brackets)", a2(f"Claude Opus 5.5 via AWS Bedrock, {LINK}"), SAME)

# ---- self-check
SELF = dict(err="names only a self-check")
NOSELF = dict(noerr_like="self-check")
case("S01 'self-check' -> error", keys(arb="Claude Opus, self-check"), SELF)
case("S02 'not a self-check' -> ok", keys(arb="Claude Opus, not a self-check"), NOSELF)
case("S03 'same session' -> error", keys(arb="Claude Opus, same session"), SELF)
case("S04 'same-session' (hyphen) -> error", keys(arb="Claude Opus, same-session"), SELF)
case("S05 'the generating session' -> error", keys(arb="Claude Opus, the generating session"), SELF)
case("S06 'new session (not the generating session)' -> ok", keys(arb="Claude Opus, new session (not the generating session)"), NOSELF)
case("S07 'new session, unlike the generating session' -> ok", keys(arb="Claude Opus, new session, unlike the generating session"), NOSELF)
case("S08 'self‑check' (non-breaking hyphen) -> error", keys(arb="Claude Opus, self‑check"), SELF)
case("S09 'selfcheck' -> error", keys(arb="Claude Opus, selfcheck"), SELF)
case("S10 'no self-check: a new session' -> ok", keys(arb="Claude Opus, no self-check: a new session"), NOSELF)
case("S11 'self-check' and another reviewer -> ok (not only)", keys(arb="Claude Opus, self-check", extra="AI-Reviewed-by: GPT Sol, new session\n"), NOSELF)
case("S12 'reviewed its own work' -> ? (not in the key-line words)", keys(arb="Claude Opus, reviewed its own work"), NOSELF)
case("S13 'a session separate from the generating session' -> ok", keys(arb="Claude Opus, a session separate from the generating session"), NOSELF)
case("S14 'session other than the generating one; not same session' -> ok", keys(arb="Claude Opus, not the same session"), NOSELF)
case("S15 'self-checked by a fresh session' -> ?", keys(arb="Claude Opus, fresh session, not self-checked"), NOSELF)

# ---- template boxes
T = template()
TV = dict(G="G3", H="H1", A="A1", asb=["Claude Opus (Anthropic)"], rb=["jane"], noerr=True)
case("B01 baseline template", T, TV, author="jane")
case("B02 [X] upper case", T.replace("[x]", "[X]"), TV, author="jane")
case("B03 '*' list marker", T.replace("- [", "* ["), TV, author="jane")
case("B04 '+' list marker -> not boxes", T.replace("- [", "+ ["), dict(G=None, H=None, A=None), author="jane")
case("B05 numbered list -> not boxes", T.replace("- [", "1. ["), dict(G=None, H=None, A=None), author="jane")
case("B06 nested indentation (2 spaces)", T.replace("- [", "  - ["), TV, author="jane")
case("B07 tab indentation", T.replace("- [", "\t- ["), TV, author="jane")
case("B08 no space after box '- [x]**G3**' -> not a box", T.replace("- [x] **G3**", "- [x]**G3**"), dict(G="TODO"), author="jane")
case("B09 tab after box", T.replace("- [x] **G3**", "- [x]\t**G3**"), TV, author="jane")
case("B10 level not bold '- [x] G3' -> not a level box", T.replace("- [x] **G3**", "- [x] G3"), dict(G="TODO"), author="jane")
case("B11 two ticked G -> error", template(g=["G2", "G3"]), dict(err="more than one generation"), author="jane")
case("B12 no G ticked -> TODO", template(g=None), dict(G="TODO", err="TODO"), author="jane")
case("B13 H boxes ticked out of order (H0,H2 not H1) -> H2", template(h=["H0", "H2"]), dict(H="H2"), author="jane")
case("B14 no H ticked -> TODO", template(h=[]), dict(H="TODO", err="TODO"), author="jane")
case("B15 no A ticked -> A0", template(a=None, findings=""), dict(A="A0", arb=[], noerr=True), author="jane")
case("B16 A0 and A2 ticked -> A2", template(a="A2", a2_model=f"GPT Sol (OpenAI), {LINK}").replace(box(False, "A0", "No independent AI review"), box(True, "A0", "No independent AI review")), dict(A="A2", arb=[f"GPT Sol (OpenAI), {LINK}"], noerr=True), author="jane")
case("B17 A1 without Model text -> models of Assisted-by, new session", T, dict(arb=["Claude Opus (Anthropic), new session without the generating conversation"]), author="jane")
case("B18 A1 with 'Model:' text", template(a1_text="A new session checked it. Model: GPT Sol (OpenAI)"), dict(A="A1", arb=["GPT Sol (OpenAI)"]), author="jane")
case("B19 A2 without model text -> needs name", template(a="A2"), dict(err="needs AI-Reviewed-by"), author="jane")
case("B20 **Other:** with text", template(models=(), other="Gemini 3 Pro (Google)"), dict(asb=["Gemini 3 Pro (Google)"], noerr=True), author="jane")
case("B21 **Other:** ticked but empty -> no model", template(models=(), other=""), dict(err="needs Assisted-by"), author="jane")
case("B22 model box before G boxes -> not counted", "- [x] **Claude Opus** (Anthropic)\n" + template(models=()), dict(err="needs Assisted-by"), author="jane")
case("B23 model box after H boxes -> not counted", template(models=()).replace(box(False, "A0", "No independent AI review"), "- [x] **Claude Opus** (Anthropic)\n" + box(False, "A0", "No independent AI review")), dict(err="needs Assisted-by"), author="jane")
case("B24 model box between two G boxes (before the LAST G box) -> not counted per contract",
     "- [ ] **G0** x\n- [x] **Claude Opus** (Anthropic)\n- [x] **G3** x\n- [x] **H1** x\n- [x] **A0** x\n", dict(asb=[]), author="jane")
case("B25 key lines + ticked boxes -> error", T + "AI-Generation: G3\nAssisted-by: X\n", dict(err="both"), author="jane")
case("B26 key lines + template with NO box ticked -> not 'ticked boxes', no 'both' error",
     template(g=None, models=(), h=[], a=None, findings="") + keys(), dict(G="G3", H="H1", A="A1", noerr=True), author="jane")
case("B27 ticked A1 'its own work' under v4 -> error", template(a1_text="The generating session checked its own work"), dict(err="before version 4"), author="jane")
case("B28 ticked A1 'not a self-check' under v4 -> no old-template error", template(a1_text="A new session, not a self-check, checked the change"), dict(noerr_like="before version 4"), author="jane")
case("B29 '**Breaking change**' ticked between G and H -> counted as model (grammar)",
     template().replace("- [ ] **Other:**", "- [x] **Breaking change**\n- [ ] **Other:**"), dict(asb=["Claude Opus (Anthropic)", "Breaking change"]), author="jane")
case("B30 boxes inside a fence -> not counted", "```\n" + T + "```\n", dict(G=None, H=None, A=None), author="jane")
case("B31 boxes inside a comment -> not counted", "<!--\n" + T + "-->\n", dict(G=None, H=None, A=None), author="jane")
case("B32 A3 box, findings line directly after (no blank line) -> reviewer is the box text only",
     template(a="A3", a3_model=f"GPT Sol (OpenAI), {LINK}").replace("\n\nAI-Review-Findings", "\nAI-Review-Findings"),
     dict(A="A3", arb=[f"GPT Sol (OpenAI), {LINK}"], F="none"), author="jane")
case("B33 model box followed by a wrapped line -> ?",
     template().replace("- [x] **Claude Opus** (Anthropic)", "- [x] **Claude Opus** (Anthropic)\n  version 5.5"),
     dict(asb=["Claude Opus (Anthropic)"]), author="jane")
case("B34 bold model incl. vendor '**Claude Opus 5.5 (Anthropic)**'",
     template(models=()).replace("- [ ] **Other:**", "- [x] **Claude Opus 5.5 (Anthropic)**\n- [ ] **Other:**"), dict(asb=["Claude Opus 5.5 (Anthropic)"], noerr=True), author="jane")
case("B35 model box with extra text after vendor -> not a model", template(models=()).replace("- [ ] **Other:**", "- [x] **Claude Opus** (Anthropic) 5.5\n- [ ] **Other:**"), dict(err="needs Assisted-by"), author="jane")
case("B36 '**G3**' with CRLF", T, TV, author="jane", newline="\r\n")
case("B37 '- [x] **g3**' lower-case level box -> not a level box", T.replace("**G3**", "**g3**"), dict(G="TODO"), author="jane")
case("B38 A box: reviewer after 'Models:' (not 'Model ...:')?", template(a="A2", a2_model="").replace("Model and report:", "Models:") .replace("Models:", f"Models: GPT Sol (OpenAI), {LINK}"), dict(arb=[f"GPT Sol (OpenAI), {LINK}"]), author="jane")
case("B39 no author given -> H box has no name -> error", T, dict(err="needs Reviewed-by"))
case("B40 inline comment on a box line", T.replace("- [x] **G3** text", "- [x] **G3** text <!-- agent -->"), TV, author="jane")
case("B41 ticked A1 'self check' with Model: text of another session", template(a1_text="no self-check. Model: GPT Sol"), dict(noerr_like="before version 4"), author="jane")

# ---- responsible person (bot-authored PR)
BOT = "dependabot[bot]"
case("R01 bot PR + 'Responsible person: @jane' -> Reviewed-by jane", T + "\nResponsible person: @jane\n", dict(rb=["jane"], noerr=True), author=BOT)
case("R02 bot PR without the line -> error", T, dict(err="Responsible person"), author=BOT)
case("R03 bot PR, responsible is a bot -> error", T + "\nResponsible person: @renovate[bot]\n", dict(err="bot account"), author=BOT)
case("R04 bot PR, bulleted '- Responsible person: @jane' -> not a line of its own", T + "\n- Responsible person: @jane\n", dict(err="Responsible person"), author=BOT)
case("R05 bot PR, lower case, no @ 'responsible person: jane'", T + "\nresponsible person: jane\n", dict(rb=["jane"]), author=BOT)
case("R06 bot PR, line in a comment -> not read", T + "\n<!-- Responsible person: @jane -->\n", dict(err="Responsible person"), author=BOT)
case("R07 bot PR, placeholder '@<human login>' -> error", T + "\nResponsible person: @<human login>\n", dict(err="Responsible person"), author=BOT)
case("R08 human PR + Responsible line -> author counts", T + "\nResponsible person: @bob\n", dict(rb=["jane"]), author="jane")
case("R09 bot PR, two different responsible lines -> ?", T + "\nResponsible person: @jane\nResponsible person: @bob\n", dict(rb=["jane"]), author=BOT)
case("R10 bot PR, trailing text after login", T + "\nResponsible person: @jane (maintainer)\n", dict(err="Responsible person"), author=BOT)

# ---- TODO
case("T01 G TODO, others checked", keys(g="TODO"), dict(G="TODO", err="AI-Generation is still TODO"))
case("T02 Assisted-by TODO", keys(asb="TODO"), dict(err="Assisted-by is still TODO"))
case("T03 G0 + Assisted-by TODO", keys(g="G0", asb="TODO"), dict(err="Assisted-by is still TODO"))
case("T04 AI-Review TODO + AI-Reviewed-by TODO", keys(a="TODO", arb="TODO", f=None), dict(A="TODO", err="AI-Review is still TODO"))
case("T05 Reviewed-by TODO", keys(rb="TODO"), dict(err="Reviewed-by is still TODO"))
case("T06 A2 with AI-Reviewed-by TODO", keys(a="A2", arb="TODO"), dict(err="AI-Reviewed-by is still TODO"))
case("T07 all TODO (pr-body fallback as is)", "AI-Generation: TODO\nHuman-Review: TODO\nReviewed-by: TODO\nAI-Review: A0\nAssisted-by: TODO\n", dict(G="TODO", H="TODO", A="A0"))

# ---- version 3 vs 4
case("V01 v3: key lines A1 -> A0 (self-check scale)", keys(a="A1", arb="Claude Opus, self-check", f=None), dict(A="A0", arb=[]), version=3)
case("V02 v3: key lines A2 -> A1", keys(a="A2", arb="Claude Opus, new session", f=None), dict(A="A1"), version=3)
case("V03 v3: key lines A3 stays A3", keys(a="A3", arb=f"GPT Sol, {LINK}", f=None), dict(A="A3"), version=3)
case("V04 v3: old template A1 'its own work' -> A0", template(a1_text="The generating session checked its own work"), dict(A="A0", noerr_like="before version 4"), author="jane", version=3)
case("V05 v3: today's template A1 -> A1 (today's scale)", T, dict(A="A1", arb=["Claude Opus (Anthropic), new session without the generating conversation"]), author="jane", version=3)
case("V06 v3: today's template A1 without findings -> needs findings", template(findings=""), dict(err="needs a line"), author="jane", version=3)
case("V07 v4: key lines A1 no findings -> needs findings", keys(f=None), dict(err="needs a line"))
case("V08 v3: key lines A2 without findings -> no findings needed", keys(a="A2", arb="Claude Opus, new session", f=None), dict(noerr_like="needs a line"), version=3)


def main():
    bad = 0
    for name, text, exp, kw in CASES:
        obs = run(text, **kw)
        ok = check(exp, obs)
        bad += not ok
        e = ", ".join(f"{k}={v!r}" for k, v in exp.items())
        print(f"{'OK      ' if ok else 'MISMATCH'} | {name} | expected: {e} | observed: {short(obs)}")
    print(f"\n{len(CASES)} cases, {bad} mismatches")


main()
