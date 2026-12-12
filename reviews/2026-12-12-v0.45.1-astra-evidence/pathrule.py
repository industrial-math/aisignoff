from pathlib import Path
ROOT = Path('/tmp/v0451-review/T-20261212-1')
if Path.cwd().resolve() != ROOT or Path(__file__).resolve().parent != ROOT:
    raise SystemExit("Run in the scratch folder only")
from common import *
for strict in ('old',):
    print('strict',strict)
    r=Repo(G+f'[[model]]\nname = "Reviewer"\ntier = 1\n[[review]]\npath = "{strict}"\nmin-tier = 2\n')
    r.write('f','base\n')
    r.commit()
    r.write('old','review me\n')
    c=r.commit()
    r.git('mv','old','new')
    r.commit()
    for path in ('old','new',None):
        print('target',path)
        b='branch'+str(path)
        r.start(b)
        if r.review(*([path] if path else []),mode=('--commit',c)):
            r.record(target=f'commit = "{c}"\npath = "{path}"')
        r.commit()
        r.check(desc='')
        r.switch()
