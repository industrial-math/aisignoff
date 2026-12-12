from pathlib import Path
ROOT = Path('/tmp/v0451-review/T-20261212-1')
if Path.cwd().resolve() != ROOT or Path(__file__).resolve().parent != ROOT:
    raise SystemExit("Run in the scratch folder only")
from common import *
r=Repo()
r.write('f','first\n')
r.commit(desc=D.replace('Jane','\U000323b0\U000323b1'))
for interp in ([],['/usr/bin/python3']):
    e={**env,'PYTHONPATH':'/workspace/python/aisignoff/src'}
    print('interpreter',interp or ['venv'])
    for args in (['lint'],['report','--json']):
        p=subprocess.run([*interp,A,*args],cwd=r.p,env=e,text=True,capture_output=True)
        print(*args,'exit',p.returncode,(p.stdout+p.stderr).strip() if args[0]=='lint' else json.loads(p.stdout)['files'][0])
