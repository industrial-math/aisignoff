from pathlib import Path
ROOT = Path('/tmp/v0451-review/T-20261212-1')
if Path.cwd().resolve() != ROOT or Path(__file__).resolve().parent != ROOT:
    raise SystemExit("Run in the scratch folder only")
from common import *
desc='AI-Generation: G3\nAssisted-by: GPT Sol 6 (OpenAI)\nHuman-Review: H1\nReviewed-by: Jane\n'
for g in (None,G,G+'[[model]]\nname="GPT Sol"\ntier=1\n'):
    print('gate',g)
    r=Repo(g)
    r.write('f','original\n')
    r.commit()
    r.start('review')
    r.write('reviews/report.md','report\n')
    r.review('f',mode=(),level='A2',who='GPT Sol 6 (OpenAI), reviews/report.md')
    r.commit()
    r.check(desc='')
    r.merge('review',desc='')
    r.write('f','other\n')
    r.commit()
    r.start()
    r.write('f','original\n')
    r.commit(desc=desc)
    r.check(desc=desc)
    r.review('f',level='A1',name='second',who='GPT Sol 6 (OpenAI), new session')
    r.commit()
    r.check(desc=desc)
    r.merge(desc=desc)
    r.show()
    r.run('lint')
