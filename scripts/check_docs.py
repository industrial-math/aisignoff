#!/usr/bin/env python3
"""Check command examples, local links, list items and Breaking migrations in the documentation."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import io
from itertools import chain
from pathlib import Path
import re
import shlex
import sys
import unicodedata
from urllib.parse import unquote, urlsplit

from aisignoff.cli import _parser

ROOT = Path(__file__).resolve().parents[1]
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
INLINE_CODE = re.compile(r"(`+)(.*?)\1")
LINK = re.compile(r"(?<!\\)\]\(\s*(?:<([^>]+)>|([^\s)]+))")
REFERENCE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?([^\s>]+)>?")
HTML_LINK = re.compile(r"\b(?:href|src)=[\"']([^\"']+)[\"']")
EXPLICIT_ID = re.compile(r"\s*\{:\s*#([\w.-]+)\s*\}$")
SHELL_FD = re.compile(r"""('(?:[^']*)'|"(?:\\.|[^"\\])*")|(?<!\S)[0-9]+(?=[<>])""")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
BREAKING = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?\*\*Breaking\b")
CHANGELOGS = ("changelog.md", "changelog-0x.md")  # the current changelog and the archive of 0.x
UPGRADES = ("migrating.md", "migrating-0x.md")  # the upgrade to 1.0 and the archive of 0.x


def markdown(path):
    """Yield source line numbers and logical lines, with a flag for fenced content."""
    fence = None
    pending = ""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        marker = FENCE.match(line)
        if marker and fence is None:
            fence = marker[1]
        elif marker and marker[1].startswith(fence) and not marker[2].strip():
            fence = None
        elif fence is not None:
            if not pending:
                start = number
            if line.endswith("\\"):
                pending += line[:-1]
            else:
                yield start, pending + line, True
                pending = ""
        else:
            yield number, line, False


def shell_calls(line):
    """Extract aisignoff argv from shell examples, including YAML run lines."""
    line = re.sub(r"^\s*(?:\$\s+|run:\s*)?", "", line)
    if not re.search(r"(?:^|\s|[;&|])aisignoff(?:\s|$)", line):
        return
    # An attached descriptor belongs to the redirection, while a spaced
    # number (such as --depth 2) is still an argument.
    line = SHELL_FD.sub(lambda match: match[1] or "", line)
    lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|<>")
    lexer.whitespace_split = True
    command = []
    tokens = chain(lexer, (";",))
    for token in tokens:
        if token in {";", "&", "&&", "|", "||"}:
            while command and re.fullmatch(r"(?:[A-Za-z_]\w*=.*|env|time|if|then|do|!)", command[0]):
                command.pop(0)
            if command[:1] == ["aisignoff"]:
                yield command[1:]
            if (command and command[1:3] == ["-m", "aisignoff"]
                    and re.fullmatch(r"python(?:3(?:\.\d+)?)?", command[0])):
                yield command[3:]
            command = []
        elif re.fullmatch(r"[<>]+&?", token):
            # Omit the shell's redirection target. Options can follow it.
            next(tokens, None)
        else:
            command.append(token)


def heading_ids(lines):
    ids = set()
    for _, line, fenced in lines:
        if fenced:
            continue
        ids.update(re.findall(r"\b(?:id|name)=[\"']([^\"']+)[\"']", line))
        heading = HEADING.match(line)
        if heading:
            explicit = EXPLICIT_ID.search(heading[1])
            if explicit:
                ids.add(explicit[1])
                continue
            title = unicodedata.normalize("NFKD", heading[1]).encode("ascii", "ignore").decode()
            slug = re.sub(r"[^\w\s-]", "", title.lower()).strip()
            slug = re.sub(r"[-\s]+", "-", slug)
            anchor = slug
            suffix = 1
            while anchor in ids:
                anchor = f"{slug}_{suffix}"
                suffix += 1
            ids.add(anchor)
    return ids


def folded_list_items(lines):
    """Yield the line numbers of list items right below a paragraph line.

    The site's Markdown needs a blank line before a list that follows a paragraph, also inside a list item; without
    it the item is folded into the paragraph and its marker shows as text.
    """
    opener = None  # the first line of the current run of lines without a blank line
    for number, line, fenced in lines:
        if fenced or not line.strip() or HEADING.match(line):
            opener = None
        elif opener is None:
            opener = line
        elif LIST_ITEM.match(line) and not LIST_ITEM.match(opener):
            yield number
            opener = line  # one problem per folded list


def local_links(line):
    prose = INLINE_CODE.sub("", line)
    yield from (match[1] or match[2] for match in LINK.finditer(prose))
    yield from (match[1] for match in REFERENCE.finditer(prose))
    yield from HTML_LINK.findall(prose)


def breaking_versions(lines):
    version = None
    for _, line, fenced in lines:
        if fenced:
            continue
        if line.startswith("## "):
            heading = re.match(r"## (\d+\.\d+\.\d+(?:rc\d+)?)\b", line)
            version = heading[1] if heading else None
        if version and BREAKING.match(line):
            yield version


def check(root=ROOT):
    """Return every problem with a source location."""
    docs = root / "docs"
    pages = sorted(docs.rglob("*.md"))
    snippets = sorted(docs.glob("*.md")) + sorted((root / "src/aisignoff/guides").glob("*.md"))
    sources = {path: list(markdown(path)) for path in sorted(set(pages) | set(snippets))}
    anchors = {path.resolve(): heading_ids(sources[path]) for path in pages}
    parser = _parser()
    problems = []
    for path in snippets:
        for number, line, fenced in sources[path]:
            if not fenced:
                continue
            try:
                for argv in shell_calls(line):
                    # --help and --version are successful parser exits.
                    output = io.StringIO()
                    with redirect_stderr(output), redirect_stdout(output):
                        try:
                            args = parser.parse_args(argv)
                        except SystemExit as error:
                            if error.code == 0:
                                continue
                            raise ValueError(output.getvalue().strip().splitlines()[-1]) from None
                    if not hasattr(args, "func"):
                        raise ValueError("missing aisignoff command")
            except ValueError as error:
                problems.append(f"{path.relative_to(root)}:{number}: {error}")
    for path in pages:
        for number, line, fenced in sources[path]:
            for link in () if fenced else local_links(line):
                url = urlsplit(link)
                if url.scheme or url.netloc or url.path.startswith("/"):
                    continue
                target = (path.parent / unquote(url.path)).resolve() if url.path else path.resolve()
                if not target.exists() or (url.fragment and target in anchors
                                           and unquote(url.fragment) not in anchors[target]):
                    problems.append(f"{path.relative_to(root)}:{number}: unresolved link {link}")
    for path in sorted(set(pages) | set(snippets)):
        for number in folded_list_items(sources[path]):
            problems.append(f"{path.relative_to(root)}:{number}: list item right below a paragraph, add a blank line")
    # The upgrade notes of 0.x and the changelog of 0.x are archive pages next to the current ones; a Breaking
    # release of either changelog needs its "To" section on either upgrade page.
    migrations = set()
    for name in UPGRADES:
        for _, line, fenced in sources.get(docs / name, ()):
            if not fenced and (heading := re.match(r"## To (\d+\.\d+(?:\.\d+(?:rc\d+)?)?)\b", line)):
                version = heading[1]
                migrations.add(version + ".0" if version.count(".") == 1 else version)
            if not fenced and (row := re.match(r"\| \[(\d+\.\d+\.\d+(?:rc\d+)?)\]\(changelog(?:-0x)?\.md#", line)):
                migrations.add(row[1])
    breaking = set()
    for name in CHANGELOGS:
        breaking.update(breaking_versions(sources.get(docs / name, ())))
    for missing in sorted(breaking - migrations):
        problems.append(f"docs/migrating.md: missing To {missing} for a Breaking changelog release")
    return problems


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    problems = check()
    for problem in problems:
        print(problem, file=sys.stderr)
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
