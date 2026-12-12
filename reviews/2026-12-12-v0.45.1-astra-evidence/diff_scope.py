from pathlib import Path
ROOT = Path('/tmp/v0451-review/T-20261212-1')
if Path.cwd().resolve() != ROOT or Path(__file__).resolve().parent != ROOT:
    raise SystemExit("Run in the scratch folder only")
from common import *
r=Repo()
r.write('f','first\n')
r.commit()
r.start()
r.write('f','first\nsecond\n')
r.commit()
r.review('f')
for phase in ('uncommitted','committed','stale'):
    if phase=='committed':r.commit()
    if phase=='stale':
        r.write('f','first\nsecond\nthird\n')
        r.commit()
    print(phase)
    r.check()
    r.show(*r.opts())
    q=r.invoke('diff','main','--json',*r.opts()[:2])
    if q.returncode:print(q.stderr);break
    j=json.loads(q.stdout)
    print('diff',j['attested'],j['total']['levels_added'],j['problems'])
r.switch()
r.write('f','first\nsecond\n')
r.commit()
r.start('whole')
r.review('f',mode=())
r.commit()
r.check(desc='')
r.show(*r.opts(desc=''))
print('whole',json.loads(r.invoke('diff','main','--json').stdout)['attested'])
