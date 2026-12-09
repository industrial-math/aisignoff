"""docs/gate.md: the repository's [[model]] entries 'replace the organisation's of the same name and version'.
The organisation's default (served by fakebin/gh) ranks Claude Opus 6 at tier 3; the repository's file ranks
Claude Opus 6 at tier 0 and requires min-tier 1 to write. Expected in every case: the writer is tier 0 -> fail."""
import sys
sys.path.insert(0, "/tmp/contract-review/T-20261209-5")
exec(open("/tmp/contract-review/T-20261209-5/e_gate.py").read().split("V = 'version = 1")[0])
N[0] = 200
RULES = '[[develop]]\npath = "**"\nmin-tier = 1\n[[review]]\npath = "**"\n'
D = desc(ai="A0", reviewer=None, writer="Claude Opus 6 (Anthropic) [effort=high]")
def org(vendor): return f'version = 1\n[[model]]\nname = "Claude Opus"\n{vendor}version = "6"\ntier = 3\n' + '[[develop]]\npath = "**"\n[[review]]\npath = "**"\n'
def repo(vendor): return f'version = 1\n[[model]]\nname = "Claude Opus"\n{vendor}version = "6"\ntier = 0\n' + RULES
case("org with vendor, repo with vendor (same name, vendor, version)", repo('vendor = "Anthropic"\n'), org=org('vendor = "Anthropic"\n'), d=D)
case("org with vendor, repo WITHOUT vendor (same name and version)", repo(''), org=org('vendor = "Anthropic"\n'), d=D)
case("org WITHOUT vendor, repo with vendor (same name and version)", repo('vendor = "Anthropic"\n'), org=org(''), d=D)
