#!/workspace/python/aisignoff/.venv/bin/python -B
import importlib.util
import tomllib
from pathlib import Path

root = Path("/workspace/python/aisignoff")
spec = importlib.util.spec_from_file_location("corpus_manifest", root / "scripts/corpus_manifest.py")
manifest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manifest)

case = '''description = "example"
contract = "5.1"
[[step]]
write = { "app.py" = ["pass"] }
commit = "Add code"
[expect]
"app.py" = ["G0 H1 A0 F-"]
'''
description_edit = case.replace('description = "example"', 'description = "illustration"')
citation_edit = case.replace('contract = "5.1"', 'contract = "5.2"')
a, b = tomllib.loads(case), tomllib.loads(citation_edit)
print("Same steps and expectations:", (a["step"], a["expect"]) == (b["step"], b["expect"]))
print("Description edit keeps digest:", manifest.digest(case) == manifest.digest(description_edit))
print("Section-reference edit keeps digest:", manifest.digest(case) == manifest.digest(citation_edit))
