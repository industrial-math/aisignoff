from pathlib import Path
ROOT = Path('/tmp/v0451-review/T-20261212-1')
if Path.cwd().resolve() != ROOT or Path(__file__).resolve().parent != ROOT:
    raise SystemExit("Run in the scratch folder only")
from common import *
for squash in (False,True):
    print("squash" if squash else "merge")
    r=Repo()
    r.write('f','first\n')
    r.commit(desc='')
    # declare the existing file without giving generation to a commit
    r.write('SIGNOFF.toml',S+'[[annotations]]\npath="**"\nAI-Generation="G0"\nHuman-Review="H1"\nReviewed-by="Jane"\n')
    r.commit(desc='')
    r.start()
    r.write('a','one\n')
    r.write('b','two\n')
    r.commit()
    r.review('a',level='A2',who='Reviewer, reviews/a.md',finding='none')
    r.write('reviews/a.md','Reviewed a only\n')
    r.commit()
    r.merge(preview=True)
    r.check(base='HEAD^1')
    print('pull_request',json.loads(r.invoke('report','--json',*r.opts(base='HEAD^1')).stdout)['pull_request'])
    r.merge(squash=squash)
    r.show()
    r.run('badge','--commits','--markdown')
    print((r.p/'badges/ai-review.json').read_text())
