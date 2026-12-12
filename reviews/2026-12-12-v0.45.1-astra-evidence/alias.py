from pathlib import Path
ROOT = Path('/tmp/v0451-review/T-20261212-1')
if Path.cwd().resolve() != ROOT or Path(__file__).resolve().parent != ROOT:
    raise SystemExit("Run in the scratch folder only")

from common import *
r=Repo()
r.write('a','red\n')
r.write('b','blue\n')
c=r.commit()
r.git('mv','a','x')
r.commit()
r.start('review')
r.record(target=f'commit = "{c}"\npath = "x"')
r.commit()
r.check(desc='')
r.merge('review',desc='')
r.show()
for n,(a,b) in enumerate([('x','z'),('b','x')]):
    print('rename',a,'to',b)
    branch='rename'+str(n)
    r.start(branch)
    r.git('mv',a,b)
    r.commit()
    r.check()
    r.merge(branch)
    r.show()
print(r.git('grep','-e','red','-e','blue','--','x','z'))
r.run('lint')
