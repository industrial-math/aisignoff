from pathlib import Path
ROOT = Path('/tmp/v0451-review/T-20261212-1')
if Path.cwd().resolve() != ROOT or Path(__file__).resolve().parent != ROOT:
    raise SystemExit("Run in the scratch folder only")
from common import *
for action in ('edit',):
    for squash in (False,True):
        print(action,'squash' if squash else 'merge')
        r=Repo()
        r.write('f','first\n')
        c=r.commit()
        r.start('review')
        r.review('f',mode=('--commit',c))
        r.commit()
        r.check(desc='')
        r.merge('review',desc='')
        r.show()
        r.start()
        if action=='edit':
            name='reviews/r.toml'
            r.write(name,(r.p/name).read_text().replace('major','none'))
        else:
            r.write('f','first\nsecond\n')
            r.commit()
            r.review(name='more')
        r.commit()
        r.switch()
        r.git('mv','reviews','checks')
        r.write('SIGNOFF.toml',S+'[review]\ndir = "checks"\n')
        r.commit('move')
        r.show()
        r.switch('pr')
        r.check()
        try:r.merge(preview=True)
        except subprocess.CalledProcessError:
            print('git conflict'); continue
        print('preview',r.git('diff','HEAD^1','HEAD','--','checks'))
        r.check(base='HEAD^1')
        r.show(*r.opts(base='HEAD^1'))
        r.merge(squash=squash)
        r.show()
        r.run('lint')
