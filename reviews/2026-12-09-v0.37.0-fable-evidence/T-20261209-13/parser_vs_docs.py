"""Finding support: the argparse parser of aisignoff against docs/commands.md.
Run: /workspace/python/aisignoff/.venv/bin/python parser_vs_docs.py"""
import argparse, re, sys
from pathlib import Path
captured = {}
orig = argparse.ArgumentParser.parse_args
def grab(self, argv=None, ns=None):
    captured["p"] = self
    raise SystemExit(0)
argparse.ArgumentParser.parse_args = grab
from aisignoff import cli
try:
    cli._main(["lint"])
except SystemExit:
    pass
argparse.ArgumentParser.parse_args = orig
parser = captured["p"]
subs = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction)).choices
doc = Path("/workspace/python/aisignoff/docs/commands.md").read_text()
# sections by command
sections = {}
for m in re.finditer(r"^## (\S+)\n(.*?)(?=^## |\Z)", doc, re.S | re.M):
    sections[m.group(1)] = m.group(2)
generic = doc.split("## init")[0]
print("commands in parser:", sorted(subs))
print("sections in docs  :", sorted(sections))
for name, p in subs.items():
    sec = sections.get(name, "")
    for a in p._actions:
        if isinstance(a, argparse._HelpAction):
            continue
        for o in a.option_strings or [a.dest]:
            if not o.startswith("-"):
                continue
            where = "section" if re.search(re.escape(o) + r"(?![\w-])", sec) else ("generic" if re.search(re.escape(o) + r"(?![\w-])", generic) else "MISSING")
            dflt = a.default
            print(f"{name:9s} {o:26s} default={dflt!r:10} choices={a.choices} nargs={a.nargs} documented:{where}")
# reverse: options the docs name that no command has
alldoc = set(re.findall(r"(?<![\w-])(--[a-z][a-z-]+)", doc))
allp = {o for p in subs.values() for a in p._actions for o in a.option_strings} | {"--root", "--version"}
print("in docs, not in parser:", sorted(alldoc - allp))
print("in parser, not in docs:", sorted(allp - alldoc))
