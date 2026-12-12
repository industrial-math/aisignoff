from pathlib import Path
ROOT = Path('/tmp/v0451-review/T-20261212-1')
if Path.cwd().resolve() != ROOT or Path(__file__).resolve().parent != ROOT:
    raise SystemExit("Run in the scratch folder only")
from common import *
r=Repo()
r.write('f','prior\n')
r.commit()
r.start()
r.write('f','prior\nnew\n')
r.commit()
r.review()
r.commit()
r.check()
r.merge()
def report():
    for interp in ([],['/usr/bin/python3']):
        e={**env,'PYTHONPATH':'/workspace/python/aisignoff/src'}
        p=subprocess.run([*interp,A,'report','--json'],cwd=r.p,env=e,text=True,capture_output=True)
        print(interp or ['venv'],p.returncode,[(k['runs'],k['AI-Review'],k['Findings']) for k in json.loads(p.stdout)['files'][0]['parts']] if not p.returncode else p.stderr)
r.write('SIGNOFF.toml',S+'[review]\ndir = "rev\\x69ews"\n')
r.commit()
report()
r.write('SIGNOFF.toml',S+'[review]\ndir = "checks"\n')
r.git('mv','reviews','checks')
r.commit()
report()
