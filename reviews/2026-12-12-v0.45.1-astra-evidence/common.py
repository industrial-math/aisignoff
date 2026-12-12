from pathlib import Path
ROOT = Path('/tmp/v0451-review/T-20261212-1')
if Path.cwd().resolve() != ROOT or Path(__file__).resolve().parent != ROOT:
    raise SystemExit("Run in the scratch folder only")

import os, json, subprocess, tempfile
A = '/workspace/python/aisignoff/.venv/bin/aisignoff'
D = 'AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Jane\n'
G = 'version = 1\ninherit = false\n[[develop]]\npath = "**"\n[[review]]\npath = "**"\n'
F = '.github/aisignoff-gate.toml'
S = 'version = 4\n[history]\ndefault-branch = "main"\n'
env = {k:v for k,v in os.environ.items() if not k.startswith(('GIT_', 'GITHUB_', 'AISIGNOFF_'))}
env.update(TMPDIR=str(ROOT),PYTHONDONTWRITEBYTECODE='1',PYTHON_CPU_COUNT='2',GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1')
class Repo:
    def __init__(self, gate=None, cfg=S):
        self.p = Path(tempfile.mkdtemp(dir=ROOT))
        self.git('init','-qb','main')
        for k,v in [('user.name','Jane'),('user.email','jane@example.org'),('commit.gpgsign','false')]:
            self.git('config','--local',k,v)
        self.write('SIGNOFF.toml',cfg)
        if gate is not None: self.write(F,gate)
    def write(self,name,data):
        t=self.p/name
        t.parent.mkdir(exist_ok=True,parents=True)
        t.write_text(data)
    def git(self,*args):
        return subprocess.check_output(['git','-C',str(self.p),*args],env=env,text=True).strip()
    def commit(self,msg='change',desc=D):
        self.git('add','-A')
        self.git('commit','-qm',msg+'\n\n'+desc)
        return self.git('rev-parse','HEAD')
    def start(self,b='pr'): self.git('switch','-qc',b)
    def switch(self,b='main'): self.git('switch','-q',b)
    def merge(self,b='pr',desc=D,squash=False,preview=False):
        if preview:self.git('switch','-q','--detach','main')
        else:self.switch()
        if squash:
            self.git('merge','-q','--squash',b)
            self.commit('squash',desc)
        else:self.git('merge','-q','--no-ff','-m','merge\n\n'+desc,b)
    def invoke(self,*args,extra=None):
        return subprocess.run([A,*args],text=True,env={**env,**(extra or {})},cwd=self.p,capture_output=True)
    def run(self,*args,extra=None):
        p=self.invoke(*args,extra=extra)
        print(*args, 'exit',p.returncode,(p.stdout+p.stderr).strip(),sep=' ')
        return p.returncode
    def opts(self,desc=D,base='main'):
        tmp=ROOT/(self.p.name+'.md')
        tmp.write_text(desc)
        return ['--declare-from',str(tmp),'--base',base,'--author','Jane']
    def check(self,*args,desc=D,base='main',extra=None):
        return self.run('lint',*self.opts(desc,base),*args,extra=extra)
    def show(self,*args,extra=None):
        p=self.invoke('report','--json',*args,extra=extra)
        if p.returncode: print(p.stderr,p.stdout);return
        d=json.loads(p.stdout)
        for f in d['files']:
            print(f['path'],[(part['runs'],*(part[k] for k in ('AI-Generation','Human-Review','AI-Review','Findings','AI-Reviewed-by'))) for part in f.get('parts',[f])])
        for e in d['problems']+d.get('pull_request',{}).get('errors',[]):print(e)
    def record(self,name='r',target='commit = "self"',level='A1',who='Reviewer, new session',finding='major'):
        self.write('reviews/'+name+'.toml', f'version = 1\n[[attestations]]\n{target}\nAI-Review = "{level}"\nAI-Reviewed-by = "{who}"\nAI-Review-Findings = "{finding}"\n')
    def review(self,*paths,level='A1',who='Reviewer, new session',finding='major',name='r',mode=('--self',)):
        return self.run('attest',*mode,*paths,'-a',level,'--ai-reviewed-by',who,'--findings',finding,'--to',f'reviews/{name}.toml')
