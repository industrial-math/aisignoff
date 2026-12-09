"""Section 2.2/2.4: the result under hostile user/system configuration, environment, locale and cache."""
import hashlib, random, tempfile
from mk import *
random.seed(7)
r = Repo("iso")
r.write("SIGNOFF.toml", SIGNOFF_H)
lines = [random.choice(["}", "{", "x = 1", "", "return x", "if a:", "else:"]) for _ in range(60)]
r.write("src/f.py", "\n".join(lines) + "\n"); r.write("src/näme.txt", "a\n"); r.write("b.bin", b"\0\1")
first = r.commit("init" + decl())
for i in range(14):
    k = random.randrange(len(lines) - 6)
    blk = lines[k:k + 5]
    if i % 3 == 0: lines[k:k + 5] = []; lines[(k * 7) % len(lines):0] = blk          # move a block
    elif i % 3 == 1: lines[k:k] = blk + ["    "]                                       # duplicate a block
    else: lines[k] = lines[k] + "  # e%d" % i; lines[k + 2] = "  " + lines[k + 2]      # edit + whitespace
    if i == 5:
        r.git("switch", "-q", "-c", "pr5"); r.write("src/f.py", "\n".join(lines) + "\n"); r.commit("wip"); r.git("switch", "-q", "main")
        r.git("merge", "-q", "--no-ff", "-m", "PR 5" + decl("G2", "H2"), "pr5")
    else:
        r.write("src/f.py", "\n".join(lines) + "\n"); r.commit(f"c{i}" + decl(["G1", "G2", "G3"][i % 3], ["H0", "H1", "H2"][i % 3]) if i != 8 else f"c{i} undeclared")
# a review record, and an uncommitted edit
c2 = r.git("rev-parse", "HEAD~3")
r.write("reviews/r.md", "r\n"); r.write("reviews/r.toml", f'[[attestations]]\ncommit = "{c2}"\nAI-Review = "A1"\nAI-Reviewed-by = "X, new session"\nAI-Review-Findings = "minor"\n')
r.commit("review" + decl("G0"))
r.write("src/f.py", "\n".join(lines[:20] + ["new line"] + lines[20:]) + "\n"); r.write("untracked.log", "u\n"); r.write("crlf.txt", "a\r\nb\r\n")
def run(env=None, args=("report", "--json"), unset=()):
    e = {k: v for k, v in os.environ.items() if k not in unset}
    e.update(env or {}); e.setdefault("AISIGNOFF_NO_CACHE", "1")
    p = subprocess.run([AIS, "--root", str(r.root), *args], capture_output=True, env=e)
    return p.returncode, p.stdout, p.stderr
code, base, err = run()
assert code == 0, err
d = json.loads(base); print("baseline:", len(d["files"]), "files;", sum(len(f.get("parts", [])) for f in d["files"]), "parts; sha", hashlib.sha1(base).hexdigest()[:10])
def check(tag, **kw):
    c, o, e = run(**kw)
    same = o == base
    print(f"  {'same     ' if same else 'DIFFERENT'} exit {c}  {tag}" + ("" if same else "  | " + (e.decode(errors='replace').strip()[:200] or "output differs")))
    if not same and c == 0:
        a, b = json.loads(base), json.loads(o)
        pa = {f["path"] for f in a["files"]}; pb = {f["path"] for f in b["files"]}
        print("       files only in one:", sorted(pa ^ pb), "| files whose parts differ:", [f["path"] for f in a["files"] for g in b["files"] if f["path"] == g["path"] and f != g])
home = Path(tempfile.mkdtemp(dir=HERE))
(home / ".gitconfig").write_text("[diff]\n\talgorithm = patience\n\trenames = false\n\tindentHeuristic = false\n[blame]\n\tignoreRevsFile = %s\n[core]\n\texcludesFile = %s\n\tattributesFile = %s\n\tautocrlf = true\n\tquotePath = false\n[i18n]\n\tlogOutputEncoding = latin1\n[log]\n\tshowSignature = true\n[color]\n\tui = always\n" % (home / "ign", home / "excl", home / "attr"))
(home / "ign").write_text(c2 + "\n"); (home / "excl").write_text("src/\n*.txt\n"); (home / "attr").write_text("*.py -text -diff\n*.txt eol=crlf\n")
xdg = home / "xdg" / "git"; xdg.mkdir(parents=True); (xdg / "ignore").write_text("*.py\n"); (xdg / "attributes").write_text("*.py binary\n"); (xdg / "config").write_text("[diff]\n\talgorithm = histogram\n")
other = Repo("iso_other"); other.write("z", "z\n"); other.commit("z")
print("user and system configuration:")
check("HOME with a hostile ~/.gitconfig", env={"HOME": str(home)})
check("XDG_CONFIG_HOME with git/config, ignore, attributes", env={"XDG_CONFIG_HOME": str(home / "xdg"), "HOME": str(home)})
check("GIT_CONFIG_GLOBAL pointing at the hostile file", env={"GIT_CONFIG_GLOBAL": str(home / ".gitconfig")})
check("GIT_CONFIG_SYSTEM pointing at it", env={"GIT_CONFIG_SYSTEM": str(home / ".gitconfig"), "GIT_CONFIG_NOSYSTEM": "0"})
check("GIT_CONFIG_COUNT/KEY/VALUE diff.algorithm=patience", env={"GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "diff.algorithm", "GIT_CONFIG_VALUE_0": "patience", "GIT_CONFIG_KEY_1": "core.excludesFile", "GIT_CONFIG_VALUE_1": str(home / "excl")})
check("GIT_CONFIG_PARAMETERS", env={"GIT_CONFIG_PARAMETERS": "'diff.algorithm=patience' 'blame.ignoreRevsFile=%s'" % (home / "ign")})
print("variables that point git elsewhere:")
for k, v in (("GIT_DIR", str(other.root / ".git")), ("GIT_WORK_TREE", str(other.root)), ("GIT_INDEX_FILE", str(other.root / ".git/index")), ("GIT_ATTR_SOURCE", "HEAD~5"),
             ("GIT_DIFF_OPTS", "--unified=5"), ("GIT_EXTERNAL_DIFF", "/bin/false"), ("GIT_OBJECT_DIRECTORY", str(other.root / ".git/objects")), ("GIT_NAMESPACE", "x"),
             ("GIT_CEILING_DIRECTORIES", str(r.root.parent)), ("GIT_PAGER", "cat -A"), ("GIT_OPTIONAL_LOCKS", "0"), ("GIT_DEFAULT_HASH", "sha256"),
             ("GIT_TEST_DEFAULT_REF_FORMAT", "reftable"), ("GIT_ICASE_PATHSPECS", "1"), ("GIT_GLOB_PATHSPECS", "1"), ("GIT_NOGLOB_PATHSPECS", "1"), ("GIT_FLUSH", "1"), ("GIT_TRACE", "1"), ("GIT_TRACE2", "1"),
             ("GIT_LITERAL_PATHSPECS", "0"), ("GIT_NO_REPLACE_OBJECTS", ""), ("GIT_EXEC_PATH", "/nonexistent-exec-path"), ("GIT_ALTERNATE_OBJECT_DIRECTORIES", str(other.root / ".git/objects")), ("GIT_QUARANTINE_PATH", "/tmp"), ("GIT_NO_LAZY_FETCH", "0"), ("GIT_REFLOG_ACTION", "x"), ("GIT_ADVICE", "0"), ("GIT_MERGE_AUTOEDIT", "no"), ("GIT_COMMITTER_DATE", "1 1"), ("GIT_ASKPASS", "/bin/false")):
    check(f"{k}={v[-40:]}", env={k: v})
print("locale, time, python:")
for env in ({"LC_ALL": "C"}, {"LC_ALL": "POSIX", "LANG": "C"}, {"LC_ALL": "de_DE.ISO-8859-1", "LANG": "de_DE.ISO-8859-1", "LANGUAGE": "de"}, {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONIOENCODING": "latin-1"}, {"TZ": "Pacific/Kiritimati"}, {"PYTHONHASHSEED": "1"}, {"PYTHONHASHSEED": "2"}, {"COLUMNS": "20", "NO_COLOR": "1", "TERM": "dumb"}):
    check(" ".join(f"{k}={v}" for k, v in env.items()), env=env)
print("the repository's own configuration (2.1: counts only for content not committed yet and ignores):")
for key, val in (("diff.algorithm", "patience"), ("diff.renames", "false"), ("blame.ignoreRevsFile", str(home / "ign")), ("core.bigFileThreshold", "1"), ("diff.indentHeuristic", "false"),
                 ("core.quotePath", "false"), ("i18n.logOutputEncoding", "latin1"), ("core.excludesFile", str(home / "excl")), ("core.attributesFile", str(home / "attr")), ("diff.external", "/bin/false"),
                 ("log.showSignature", "true"), ("diff.suppressBlankEmpty", "true"), ("diff.noprefix", "true"), ("core.abbrev", "4"), ("log.mailmap", "true"), ("diff.orderFile", str(home / "excl")), ("core.ignoreCase", "true"),
                 ("blame.showEmail", "true"), ("blame.date", "relative"), ("log.date", "relative"), ("core.commentChar", "A"), ("diff.context", "9"), ("diff.interHunkContext", "9"), ("log.follow", "true"), ("diff.renameLimit", "1"), ("log.decorate", "full"), ("diff.wsErrorHighlight", "all"), ("core.whitespace", "cr-at-eol"), ("diff.ignoreSubmodules", "all"), ("diff.statGraphWidth", "1"), ("diff.colorMoved", "zebra"), ("color.ui", "always"), ("color.diff", "always"), ("core.pager", "cat -A"), ("pager.log", "true"), ("pager.blame", "true"), ("blame.coloring", "repeatedLines"), ("format.pretty", "oneline"), ("log.abbrevCommit", "true"), ("log.showRoot", "false"), ("diff.mnemonicPrefix", "true"), ("diff.relative", "true"), ("core.autocrlf", "true"), ("core.safecrlf", "true"), ("core.eol", "crlf"), ("status.showUntrackedFiles", "no"), ("core.untrackedCache", "true"), ("core.splitIndex", "true"), ("feature.manyFiles", "true"), ("core.commitGraph", "false")):
    r.git("config", key, val)
    check(f".git/config {key}={val[-30:]}")
    r.git("config", "--unset", key)
print("replace refs, grafts, info files, mailmap:")
r.git("replace", r.git("rev-parse", "HEAD~4"), first); check("git replace HEAD~4 -> the first commit"); r.git("replace", "-d", r.git("rev-parse", "HEAD~4"))
(r.root / ".git/info").mkdir(exist_ok=True); (r.root / ".git/info/grafts").write_text(r.git("rev-parse", "HEAD~4") + "\n"); check(".git/info/grafts cutting history"); (r.root / ".git/info/grafts").unlink()
(r.root / ".git/shallow").write_text(""); check("empty .git/shallow"); (r.root / ".git/shallow").unlink()
(r.root / ".mailmap").write_text("Other <o@example.org> Jane <jane@example.org>\n"); c, o, e = run(); print("  .mailmap (untracked file, one more file expected):", "names changed" if b"Other" in o.replace(b".mailmap", b"") else "names unchanged"); (r.root / ".mailmap").unlink()
print("cache (2.4, 7):")
check("with the cache, first run (writes it)", env={"AISIGNOFF_NO_CACHE": ""})
check("with the cache, second run", env={"AISIGNOFF_NO_CACHE": "0"})
print("   cache files:", sorted(p.name for p in (r.root / ".git/aisignoff").glob("*"))[:4])
for v in ("1", "true", " NO ", "0", "false", "", "off", "yes"):
    shutil.rmtree(r.root / ".git/aisignoff", ignore_errors=True); run(env={"AISIGNOFF_NO_CACHE": v})
    print(f"   AISIGNOFF_NO_CACHE={v!r}: cache {'written' if (r.root / '.git/aisignoff').exists() else 'off'}")
print("other commands under the hostile HOME: lint / badge / diff --json")
for args in (("lint",), ("diff", first, "--json"), ("report", "--tree", "--json")):
    a = run(args=args); b = run(args=args, env={"HOME": str(home), "XDG_CONFIG_HOME": str(home / "xdg"), "LC_ALL": "C", "GIT_DIR": str(other.root / ".git")})
    print("  ", "same     " if a[:2] == b[:2] else "DIFFERENT", args, a[0], b[0])
