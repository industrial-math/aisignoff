"""The pull request template a description starts from: `aisignoff pr-body`.

An agent that opens a pull request with `gh pr create --body` or the REST API gets no template:
GitHub fills it in only in the web form. This finds the template GitHub would use and prints it, so
the agent fills in the same form a person would.

GitHub's order: the repository's own template, in `.github/`, the root or `docs/` (the file name in
any case, or a `PULL_REQUEST_TEMPLATE/` folder of several), and only when the repository has none,
the default of its owner, in the owner's `.github` repository, in the same places. The owner comes
from the git remote.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

LOCATIONS = (".github", "", "docs")  # where GitHub looks, in its order
FILE = "pull_request_template.md"
FOLDER = "pull_request_template"
TIMEOUT = 10  # seconds per request to GitHub

# A declaration in "Key: value" lines, for a repository and owner without any template.
FALLBACK = """## What does this change?

<!-- What the change does and why. -->

## AI declaration

<!-- Fill in the generation level (G1, G2 or G3) and your model; leave Human-Review to the person.
     Run `aisignoff guide --role dev` for what to declare. -->

AI-Generation:
Human-Review:
Reviewed-by:
Assisted-by:
"""


RESPONSIBLE_PLACEHOLDER = "<human login>"  # never a login, so the check fails until it is replaced
_LOGIN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*$")


class PrBodyError(Exception):
    """No template can be chosen: several are offered and none was named, or the named one doesn't exist."""


@dataclass
class Template:
    text: str
    source: str  # where it came from, for the note on stderr


# ---------------------------------------------------------------- choosing among what a place offers
def _choose(files: dict[str, str], folders: dict[str, list[str]], name: str | None, where: str
            ) -> tuple[str, str] | None:
    """From the template files (location -> path) and template folders (location -> its .md paths)
    of one repository, the path to use and a label, or None if it has none. NAME picks a template
    of a folder, by its file name with or without .md."""
    if not files and not folders:
        return None
    if name:
        wanted = name.lower() if name.lower().endswith(".md") else name.lower() + ".md"
        offered = [p for loc in LOCATIONS for p in folders.get(loc, [])]
        for p in offered:
            if p.rsplit("/", 1)[-1].lower() == wanted:
                return p, p
        names = ", ".join(p.rsplit("/", 1)[-1] for p in offered) or "none"
        raise PrBodyError(f"{where} has no pull request template {name!r} (templates in a "
                          f"PULL_REQUEST_TEMPLATE folder: {names})")
    for loc in LOCATIONS:
        if loc in files:
            return files[loc], files[loc]
    offered = [p for loc in LOCATIONS for p in folders.get(loc, [])]
    if len(offered) == 1:
        return offered[0], offered[0]
    if offered:
        raise PrBodyError(f"{where} has several pull request templates: "
                          f"{', '.join(p.rsplit('/', 1)[-1] for p in offered)}. Pick one with --template NAME")
    return None


def _join(loc: str, name: str) -> str:
    return f"{loc}/{name}" if loc else name


# ---------------------------------------------------------------- the repository's own template
def git_toplevel(root: Path) -> Path:
    from .history import git_env
    try:
        # bytes, decoded as the file system names the folder in this locale
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, env=git_env())
    except FileNotFoundError:
        return root
    top = os.fsdecode(r.stdout).rstrip("\n")
    return Path(top) if r.returncode == 0 and top else root


def local(top: Path, name: str | None) -> Template | None:
    files: dict[str, str] = {}
    folders: dict[str, list[str]] = {}
    for loc in LOCATIONS:
        d = top / loc if loc else top
        try:
            entries = sorted(d.iterdir())
        except OSError:
            continue
        for e in entries:
            if e.name.lower() == FILE and e.is_file() and not e.is_symlink() and loc not in files:  # as GitHub
                files[loc] = _join(loc, e.name)
            elif e.name.lower() == FOLDER and e.is_dir() and not e.is_symlink():
                folders.setdefault(loc, []).extend(
                    _join(loc, f"{e.name}/{f.name}") for f in sorted(e.iterdir())
                    if f.is_file() and not f.is_symlink() and f.name.lower().endswith(".md"))
    chosen = _choose(files, folders, name, "this repository")
    if chosen is None:
        return None
    path, label = chosen
    try:
        return Template((top / path).read_text(encoding="utf-8"), label)
    except UnicodeDecodeError as e:
        raise PrBodyError(f"{path} isn't UTF-8 text, as GitHub reads a pull request template: {e}") from e


# ---------------------------------------------------------------- the owner's default
def shown_url(url: str) -> str:
    """A remote URL for a message: without what may be a credential (user and password, a token)."""
    return re.sub(r"^([a-z][a-z0-9+.-]*://)[^/\s]*@", r"\1", url.strip(), flags=re.I)


def owner_of(url: str) -> tuple[str, str] | None:
    """(host, owner) of a git remote URL: https://host/owner/repo(.git), git@host:owner/repo.git or
    ssh://git@host/owner/repo. A local host (a proxy in front of GitHub) reads as github.com."""
    remote = repository_of(url)
    return remote[:2] if remote else None


def _remote_parts(url: str) -> tuple[str, list[str]] | None:
    """(host, the parts of the path) of a git remote URL, None for a local path or a path of fewer than two parts.
    BadRemote: it can't be parsed, or is a network URL without a host."""
    url = url.strip()
    m = re.match(r"^(?:[\w.-]+@)?([\w.-]+):(?!//)/?(.+)$", url)  # scp-like: git@host:owner/repo
    if m and "://" not in url:
        host, path = m.group(1), m.group(2)
    else:
        try:
            parsed = urllib.parse.urlparse(url)
        except ValueError as e:
            # not the parser's own text: it can quote the user and password
            raise BadRemote(f"the git remote's URL {shown_url(url)} isn't valid") from e
        if not parsed.hostname and parsed.scheme in ("http", "https", "ssh"):
            # a slash too many, say: no local path, so it must not read as a repository without an owner
            raise BadRemote(f"the git remote's URL {shown_url(url)} names no host")
        if not parsed.hostname or parsed.scheme == "file":
            return None
        host, path = parsed.hostname, parsed.path
    parts = [p for p in path.split("/") if p]
    if len(parts) < 2:
        return None
    return host.lower(), [*parts[:-1], parts[-1].removesuffix(".git")]


def _is_proxy(host: str) -> bool:
    return host in ("localhost", "127.0.0.1", "::1") or re.fullmatch(r"[\d.]+", host) is not None


def repository_of(url: str) -> tuple[str, str, str] | None:
    """(host, owner, repository) of a git remote URL, as GitHub's API needs them."""
    remote = _remote_parts(url)
    if remote is None:
        return None
    host, parts = remote
    return "github.com" if _is_proxy(host) else host, parts[-2], parts[-1]


def identity_of(url: str) -> tuple[str, str, str] | None:
    """(host, full namespace, repository) of a git remote URL, to tell repositories apart: on GitLab a namespace can
    have several parts. None if the URL doesn't say it: the path of a proxy can hold more than the namespace."""
    remote = _remote_parts(url)
    if remote is None:
        return None
    host, parts = remote
    if _is_proxy(host):
        if len(parts) > 2:
            return None
        host = "github.com"
    return host, "/".join(parts[:-1]), parts[-1]


def remote_url(top: Path, remote: str | None) -> str | None:
    from .history import git_env
    def run(*args):
        try:
            r = subprocess.run(["git", "-C", str(top), *args], capture_output=True, text=True,
                               encoding="utf-8", errors="surrogateescape", env=git_env())
        except FileNotFoundError:
            return None
        return r.stdout.strip() if r.returncode == 0 else None
    if remote:
        return run("remote", "get-url", remote)
    names = (run("remote") or "").split()
    for name in ["origin", *names]:
        if name in names:
            return run("remote", "get-url", name)
    return None


Fetch = Callable[[str, str, str, bool], "bytes | None"]  # (host, repo, path, raw) -> body, None if missing


class Unreachable(Exception):
    """GitHub couldn't be asked: no network, no gh and not github.com, or an error other than 404."""


class BadRemote(Unreachable):
    """The git remote's URL is none, or a network URL without a host, so it names no host to ask."""


class Forbidden(Unreachable):
    """The credentials used for an API request received HTTP 403."""


class NotSignedIn(Unreachable):
    """The host isn't github.com, and gh isn't signed in to it: nothing can ask it, so no request is made. The gate
    takes this as "no organisation's default"; pr-body falls back to the built-in template."""


def gh_signed_in(host: str) -> bool:
    """Whether gh is installed and signed in to HOST, as its own configuration says (no request is made)."""
    if not shutil.which("gh"):
        return False
    try:
        # prints the token, which is read here only to be dropped: its exit code is the answer
        r = subprocess.run(["gh", "auth", "token", "--hostname", host], capture_output=True, timeout=TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and bool(r.stdout.strip())


def fetch_github(host: str, repo: str, path: str, raw: bool) -> bytes | None:
    """GET /repos/REPO/contents/PATH: the file itself (RAW) or the listing of a folder. With gh where
    it's installed and signed in (private repositories, GitHub Enterprise), else directly. A host other than
    github.com is asked only through gh signed in to it (NotSignedIn otherwise)."""
    endpoint = f"repos/{repo}/contents/{urllib.parse.quote(path)}".rstrip("/")
    accept = "application/vnd.github.raw" if raw else "application/vnd.github+json"
    return fetch_github_api(host, endpoint, accept)


def fetch_github_api(host: str, endpoint: str, accept: str = "application/vnd.github+json",
                     *, report_forbidden: bool = False) -> bytes | None:
    """Read an API endpoint via gh or a token. None denotes HTTP 404."""
    if host != "github.com" and not gh_signed_in(host):
        raise NotSignedIn(f"{host} isn't github.com, and gh isn't signed in to it")
    if shutil.which("gh"):
        # Pin the intended host even for github.com: GH_HOST may select another one.
        args = ["gh", "api", "--hostname", host, "-H", f"Accept: {accept}", endpoint]
        try:
            r = subprocess.run(args, capture_output=True, timeout=TIMEOUT * 2)
        except (OSError, subprocess.TimeoutExpired):
            r = None
        if r is not None:
            if r.returncode == 0:
                return r.stdout
            if report_forbidden and b"(HTTP 403)" in r.stderr:
                raise Forbidden("GitHub answered HTTP 403")
            # gh says "... (HTTP 404)", and the answer's message is "Not Found": only that is a missing file (not a
            # host name with 404 in it in an error of the network)
            if re.search(rb"\(HTTP 404\)", r.stderr) or re.search(rb'"message"\s*:\s*"Not Found"', r.stdout):
                return None
    if host != "github.com":
        raise Unreachable(f"gh, signed in to {host}, couldn't read it")
    req = urllib.request.Request(f"https://api.github.com/{endpoint}", headers={"Accept": accept,
                                 "User-Agent": "aisignoff"})
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        if e.code == 403 and report_forbidden:
            raise Forbidden("GitHub answered HTTP 403") from e
        raise Unreachable(f"GitHub answered {e.code} {e.reason}") from e
    except (urllib.error.URLError, OSError) as e:
        raise Unreachable(f"can't reach GitHub: {getattr(e, 'reason', e)}") from e


def remote(host: str, owner: str, name: str | None, fetch: Fetch = fetch_github) -> Template | None:
    """The owner's default template, from its .github repository."""
    repo = f"{owner}/.github"
    files: dict[str, str] = {}
    folders: dict[str, list[str]] = {}

    def listing(path: str) -> list[dict]:
        body = fetch(host, repo, path, False)
        if body is None:
            return []
        try:
            data = json.loads(body)
        except ValueError as e:
            raise Unreachable(f"GitHub's answer for {repo}/{path or '.'} isn't JSON") from e
        return data if isinstance(data, list) else []

    for loc in LOCATIONS:
        for e in sorted(listing(loc), key=lambda e: e.get("name", "")):
            n, kind = e.get("name", ""), e.get("type")
            if n.lower() == FILE and kind == "file" and loc not in files:
                files[loc] = _join(loc, n)
            elif n.lower() == FOLDER and kind == "dir":
                folders.setdefault(loc, []).extend(
                    _join(loc, f"{n}/{f['name']}") for f in sorted(listing(_join(loc, n)), key=lambda f: f["name"])
                    if f.get("type") == "file" and f["name"].lower().endswith(".md"))
    chosen = _choose(files, folders, name, repo)
    if chosen is None:
        return None
    path, label = chosen
    body = fetch(host, repo, path, True)
    if body is None:
        return None
    return Template(body.decode("utf-8", "replace"), f"{repo}: {label}")


# ---------------------------------------------------------------- putting it together
def find(root: Path, name: str | None = None, remote_name: str | None = None, offline: bool = False,
         fetch: Fetch = fetch_github) -> tuple[Template | None, str]:
    """The template GitHub would use for a pull request from ROOT, and a note on where it looked.
    None: there is none, or the owner's couldn't be read."""
    top = git_toplevel(root)
    t = local(top, name)
    if t is not None:
        return t, f"the template of this repository, {t.source}"
    if offline:
        return None, "this repository has no pull request template (the owner's default wasn't looked up: --offline)"
    url = remote_url(top, remote_name)
    if url is None:
        which = f"remote {remote_name!r}" if remote_name else "git remote"
        return None, f"this repository has no pull request template, and no {which} names its owner"
    try:
        where = owner_of(url)
    except BadRemote as e:
        return None, f"this repository has no pull request template, and {e}"
    if where is None:
        return None, f"this repository has no pull request template, and the remote {shown_url(url)} names no owner"
    host, owner = where
    try:
        t = remote(host, owner, name, fetch)
    except Unreachable as e:
        return None, (f"this repository has no pull request template, and {owner}/.github couldn't be read "
                      f"({e})")
    if t is None:
        return None, f"neither this repository nor {owner}/.github has a pull request template"
    return t, f"the default template of the owner, {t.source}"


# ---------------------------------------------------------------- pull requests opened by bots
def gh_account(host: str = "github.com") -> tuple[str | None, bool]:
    """Who gh would open the pull request as: (login, is a bot). A GitHub App's installation token,
    such as the GITHUB_TOKEN of a workflow, can't read /user and is a bot without a login of its
    own here. (None, False): gh isn't installed, isn't signed in, or can't reach GitHub."""
    from .pullrequest import is_bot
    if not shutil.which("gh"):
        return None, False
    args = ["gh", "api", "user", "--jq", ".login"]
    if host != "github.com":
        args[2:2] = ["--hostname", host]
    try:
        r = subprocess.run(args, capture_output=True, timeout=TIMEOUT * 2, text=True, encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None, False
    if r.returncode == 0 and r.stdout.strip():
        login = r.stdout.strip()
        return login, is_bot(login)
    if "Resource not accessible by integration" in r.stderr + r.stdout:
        return None, True
    return None, False


def responsible_login(value: str) -> str:
    """A --responsible value: a human's GitHub login, with or without the @."""
    from .pullrequest import is_bot
    login = value.strip().lstrip("@")
    if is_bot(login):
        raise PrBodyError(f"the responsible person {login} is a bot account; name the human who reviews the change")
    if not _LOGIN.match(login):
        raise PrBodyError(f"{value!r} is not a GitHub login")
    return login


def with_responsible(text: str, login: str | None) -> str:
    """TEXT with a line "Responsible person: @LOGIN" (a placeholder without LOGIN), which a pull
    request opened by a bot needs: below the template's comment that asks for it, else at the end.
    Unchanged when the text has one already. The line goes only where the check reads it: not below a comment that is
    part of an example, and nowhere (PrBodyError) in a text whose end is hidden."""
    from .history import _prose_lines
    from .pullrequest import responsible_person
    if responsible_person(text):
        return text
    line = f"Responsible person: @{login or RESPONSIBLE_PLACEHOLDER}"
    for m in re.finditer(r"<!--.*?-->", text, re.S):
        if "responsible person" in m.group(0).lower():
            end = text.find("\n", m.end())
            end = len(text) if end == -1 else end + 1
            rest = text[end:].lstrip("\n")
            filled = text[:end] + "\n" + line + "\n" + ("\n" + rest if rest else "")
            if line in _prose_lines(filled):
                return filled
    filled = text.rstrip("\n") + "\n\n" + line + "\n"
    if line not in _prose_lines(filled):
        raise PrBodyError("the template has a code block or a comment that is never closed, which hides the "
                          "\"Responsible person\" line from the check before the merge. Nothing was printed: close it in "
                          "the template")
    return filled


# ---------------------------------------------------------------- the models of the agent that opens it
def effort_from_environment() -> str | None:
    """The effort the agent runs with, as its harness says it: AISIGNOFF_EFFORT (any harness, a workflow or a
    person sets it), else CLAUDE_EFFORT (Claude Code sets it for the commands it runs). None: unknown."""
    for key in ("AISIGNOFF_EFFORT", "CLAUDE_EFFORT"):
        value = os.environ.get(key, "").strip().lower()
        if value:
            return value
    return None


_MODEL_BOX = re.compile(r"^(?P<lead>\s*[-*]\s+)\[ \](?P<sp>\s+)\*\*(?P<name>[^*:]+)\*\*\s*(?:\((?P<vendor>[^()]*)\))?"
                        r"\s*(?:\[(?P<tuning>[^\[\]]*)\])?\s*$")


def with_models(text: str, models: list[str], effort: str | None) -> tuple[str, list[str]]:
    """TEXT with the model boxes of MODELS ticked and their effort filled in: "Claude Opus 5" ticks
    "- [ ] **Claude Opus 5** (Anthropic) [effort=]" (a box of version 5 takes 5.5 too), with EFFORT unless the
    name gives one ("Claude Opus 5 [effort=max]"). A box takes the models that the gate's ranking would take for it
    (gate.closest), so that the declaration never names another version than MODELS does, and boxes of several vendors
    for a name without one are an error (PrBodyError). Only boxes that the check reads as models count
    (history.model_box_lines): not one in a comment or an example. A model without a box, or whose box another one of
    MODELS has taken, goes into the box "**Other:**", or without any boxes (the "Key: value" fallback) into the
    Assisted-by line. Also notes for stderr. A template that fills in generation key lines next to G boxes is an error:
    the check would read those lines until a G box is ticked, and not the model boxes."""
    from .gate import closest, names_entry, open_vendors, parse_name
    from .history import generation_in_both_forms, model_box_lines
    filled = generation_in_both_forms(text)
    if filled:
        raise PrBodyError(f"the template has G boxes and fills in {' and '.join(f'{key}:' for key in filled)} as well, so "
                          "the check before the merge may not read the model boxes that --model ticks. Leave the value of "
                          "these lines empty or remove them, or run pr-body without --model and declare in one form")
    lines = text.split("\n")
    read = model_box_lines(text)
    notes: list[str] = []
    extra: list[str] = []
    filled_other: int | None = None  # the box Other, once a model went into it
    boxes = {i: parse_name(m.group("name") + (f" ({m.group('vendor')})" if m.group("vendor") else ""))
             for i, line in enumerate(lines) if i in read and (m := _MODEL_BOX.match(line))}
    offered = list(boxes.values())
    taken: set[int] = set()
    for wanted in models:
        named = parse_name(wanted)
        level = named.tunings.get("effort") or effort
        # among all boxes of the template, also those an earlier name ticked: what is left is no answer, neither to
        # which vendor was meant nor to which version is the closest
        best = closest(named, offered)
        choices = open_vendors(named, best)
        if choices:
            raise PrBodyError(f"--model {wanted!r} names no vendor, and the template has boxes for "
                              f"{' and '.join(choices)}: give the vendor in brackets")
        found = next((i for i, box in boxes.items() if i not in taken and any(box is b for b in best)), None)
        unversioned = not best and named.version is None and any(
            box.version and names_entry(replace(named, version=box.version), box) for box in offered)
        if found is not None:
            m = _MODEL_BOX.match(lines[found])
            vendor = m.group("vendor") or named.vendor  # the name's own where the box gives none
            vendor = f" ({vendor})" if vendor else ""
            tuning = f" [effort={level}]" if level else (f" [{m.group('tuning')}]" if m.group("tuning") is not None else "")
            name = m.group('name').strip()
            box = parse_name(name)
            if named.version and tuple(box.version or ()) != tuple(named.version):
                # the box names a version family (Opus 5), the model is a version of it (Opus 5.5): the declaration
                # names the version that wrote, which the gate ranks on its own
                name = f"{box.name} {'.'.join(map(str, named.version))}"
            taken.add(found)
            lines[found] = f"{m.group('lead')}[x]{m.group('sp')}**{name}**{vendor}{tuning}"
            continue
        if unversioned:
            notes.append(f"{wanted}: it gives no version, which the template's boxes of that model do: name the version "
                         "that wrote the change")
        full = re.sub(r"\s*\[[^\[\]]*\]\s*$", "", wanted.strip()) + (f" [effort={level}]" if level else "")
        why = "its box names another --model already" if best else "no box of its own"
        other = next((i for i, line in enumerate(lines)
                      if i in read and re.match(r"^\s*[-*]\s+\[ \]\s+\*\*Other:\*\*", line)), None)
        if other is not None:
            lines[other] = re.sub(r"\[ \]", "[x]", lines[other], count=1).rstrip() + " " + full
            filled_other = other
            notes.append(f"{wanted}: {why}, so it went into the box Other")
        elif filled_other is not None:
            # a second model without a box of its own: the box Other lists several, separated by commas, as an
            # Assisted-by value does
            lines[filled_other] = lines[filled_other].rstrip() + ", " + full
            notes.append(f"{wanted}: {why}, so it went into the box Other too")
        else:
            extra.append(full)
    if extra:
        at = next((i for i, line in enumerate(lines) if re.match(r"^Assisted-by:", line)), None)
        new = [f"Assisted-by: {n}" for n in extra]
        if at is not None:
            lines[at:at + 1] = new
        else:
            notes.append(f"no model box and no Assisted-by line in the template for {', '.join(extra)}")
    if effort is None and any(not parse_name(w).tunings.get("effort") for w in models):
        notes.append("the effort is unknown (set AISIGNOFF_EFFORT, or pass --effort): without one, the gate counts "
                     "the model's default effort, or its smallest tier")
    return "\n".join(lines), notes


def missing_models(text: str, models: list[str], effort: str | None) -> list[str]:
    """Those of MODELS that the description TEXT doesn't name as writers, each with its effort, as the check before the
    merge will read it: a template can have no place for a model, or one that makes another name of it."""
    from .gate import _parts, _same, parse_name
    from .history import written_by
    written = [parse_name(part) for name in written_by(text) for part in _parts(name)]
    missing = []
    for wanted in models:
        named = parse_name(wanted)
        level = named.tunings.get("effort") or effort
        found = next((w for w in written if _same(w.name, named.name) and w.version == named.version
                      and (named.vendor is None or _same(w.vendor, named.vendor))
                      and (level is None or w.tunings.get("effort") == level)), None)
        if found is None:
            missing.append(wanted)
        else:
            written.remove(found)  # each of MODELS is a name of its own
    return missing
