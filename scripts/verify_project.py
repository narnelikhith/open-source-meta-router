"""Read-only project audit. No inference requests or installations."""
import ast
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
results = []

def report(ok, name, detail='', warning=False):
    status = 'PASS' if ok else ('WARN' if warning else 'FAIL')
    results.append(status)
    print(f'[{status}] {name}', flush=True)
    if detail:
        print(detail)

def run(args):
    return subprocess.run(args, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)

def cmd(name, args, show=True):
    r = run(args)
    report(r.returncode == 0, name, (r.stdout+r.stderr).strip() if show else '')
    return r

def environment():
    report(sys.prefix != sys.base_prefix, 'Virtual environment', sys.executable)
    report(sys.version.split()[0] == '3.12.16', 'Python version', sys.version.split()[0], True)

def dependencies():
    cmd('Dependency compatibility', ['uv','pip','check','--python',sys.executable])
    for mod in ['pydantic','dotenv','yaml','httpx','ollama','google.genai','pytest']:
        cmd('Import '+mod,[sys.executable,'-B','-c',f'import {mod}'],False)

def structure():
    for name in ['README.md','LICENSE','DATA_LICENSE','CONTRIBUTING.md','.gitignore','.env.example','requirements.txt','requirements-pilot.txt','configs/models.yaml','docs/schema.md','docs/architecture.md','data/prompts/pilot.jsonl','src/validate_data.py','src/run_sweep.py','src/inspect_run.py','tests/test_validate_data.py']:
        report(Path(name).is_file(),name)
    for name in ['src','tests','configs','docs','data/prompts','data/outputs','data/scores','runs','notebooks','scripts']:
        report(Path(name).is_dir(),name+'/')

def syntax():
    for folder in ['src','tests','scripts']:
        for p in sorted(Path(folder).rglob('*.py')):
            try:
                compile(p.read_text(encoding='utf-8-sig'),str(p),'exec')
                report(True,str(p))
            except Exception as e:
                report(False,str(p),str(e))

def imports():
    for mod in ['validate_data','run_sweep','inspect_run']:
        cmd('Import '+mod,[sys.executable,'-B','-c',f"import sys; sys.path.insert(0,'src'); import {mod}"],False)

def dataset():
    cmd('Full matrix',[sys.executable,'-B','src/validate_data.py','data/prompts/pilot.jsonl','--full-matrix'])

def tests():
    cmd('Pytest',[sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider'])

def rows(path):
    data=[json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
    if not all(isinstance(x,dict) for x in data):
        raise ValueError('Non-object JSON record')
    return data

def distribution():
    data=rows(Path('data/prompts/pilot.jsonl'))
    report(len(data)==50,'Pilot size',f'{len(data)} prompts; {len({x["intent_id"] for x in data})} intents',True)
    for key in ['language','form','task','difficulty','split','provenance','review_status']:
        print(key,dict(Counter(x.get(key) for x in data)))
    n=sum(x.get('language')!='en' and x.get('review_status')!='native_reviewed' for x in data)
    report(n==0,'Native review labels',f'{n} non-English prompts not marked reviewed',True)

def config():
    import yaml
    c=yaml.safe_load(Path('configs/models.yaml').read_text(encoding='utf-8'))
    assert isinstance(c,dict) and {'experiment','defaults','models'}<=c.keys()
    return c

def models():
    c=config(); enabled=[m for m in c['models'] if m.get('enabled')]
    report(bool(enabled),'Enabled models',str(len(enabled)))
    report(Path(c['experiment']['dataset']).is_file(),'Configured dataset')
    report(len({m.get('name') for m in enabled})==len(enabled),'Unique enabled model names')
    for m in enabled:
        report(all(m.get(k) for k in ['name','provider','model_id']),'Model '+str(m.get('name')))

def keys():
    from dotenv import dotenv_values
    env=dotenv_values('.env') if Path('.env').exists() else {}
    for m in config()['models']:
        k=m.get('api_key_env')
        if m.get('enabled') and k:
            report(bool(env.get(k) or os.getenv(k)),k+' present (authentication not tested)')

def ollama():
    r=cmd('Ollama list',['ollama','list'])
    installed={x.split()[0] for x in r.stdout.splitlines()[1:] if x.strip()}
    for m in config()['models']:
        if m.get('enabled') and m.get('provider')=='ollama':
            report(m['model_id'] in installed,'Local model '+m['model_id'])

def outputs():
    files=list(Path('data/outputs').glob('*.jsonl'))
    report(bool(files),'Existing result files',warning=True)
    for p in files:
        data=rows(p); fields=['run_id','prompt_id','model_name','repeat_index']
        keys=[tuple(x.get(k) for k in fields) for x in data]
        report(bool(data) and all(None not in k for k in keys) and len(set(keys))==len(keys) and all(k[0]==p.stem for k in keys),'Basic result integrity '+p.name)
        failed=sum(bool(x.get('error_code')) or not str(x.get('raw_output') or '').strip() for x in data)
        trunc=sum(str(x.get('finish_reason')).lower() in {'length','max_tokens','max_output_tokens'} for x in data)
        unknown=sum(x.get('cost_usd') is None for x in data)
        print(f'{len(data)} records; {failed} failed; {trunc} truncated; {unknown} unknown cost')
        report(not (failed or trunc or unknown),'Result limitations '+p.name,warning=True)

def docs():
    for name in ['README.md','docs/schema.md','docs/architecture.md','CONTRIBUTING.md']:
        s=Path(name).read_text(encoding='utf-8-sig')
        report(bool(s.strip()),name,f'{len(s.splitlines())} lines')
        if name.endswith('architecture.md'):
            sections=set(re.findall(r'^##\s+(\d+)\.',s,re.M))
            report(set(map(str,range(1,13)))<=sections,'Architecture section coverage',f'{len(sections)} sections; {s.count("```mermaid")} Mermaid blocks',True)
    report(False,'Manual documentation consistency review required',warning=True)

def git():
    r=cmd('Git status',['git','status','--short'])
    report(not r.stdout.strip(),'Clean working tree',warning=True)
    cmd('Unstaged whitespace',['git','diff','--check'])
    cmd('Staged whitespace',['git','diff','--cached','--check'])
    cmd('Latest commit',['git','--no-pager','log','-1','--oneline'])

def security():
    for p in ['.env','.venv/','.vscode/']:
        r=run(['git','check-ignore',p]); report(r.returncode==0,'Ignored '+p)
    for name,args in [('Sensitive files untracked',['git','ls-files','--','.env','.venv/']),('No .env in available history',['git','log','--all','--oneline','--','.env'])]:
        r=run(args); report(r.returncode==0 and not r.stdout.strip(),name)
    r=run(['git','ls-files','-z','--cached','--others','--exclude-standard'])
    if r.returncode: raise RuntimeError('File enumeration failed')
    pattern=re.compile(r'AIza[0-9A-Za-z_-]{35}|sk-[A-Za-z0-9_-]{20,}|Bearer\s+[A-Za-z0-9._-]{20,}')
    hits=[]; n=0
    for name in set(r.stdout.split('\0')):
        p=Path(name)
        if not p.is_file() or p.suffix not in {'.py','.md','.txt','.json','.jsonl','.yaml','.yml','.example'}: continue
        n+=1
        for i,line in enumerate(p.read_text(encoding='utf-8',errors='replace').splitlines(),1):
            if pattern.search(line): hits.append(f'{name}:{i}')
    report(not hits,f'Basic credential scan ({n} files)', '\n'.join(hits))

def main():
    print('META ROUTER - PROJECT VERIFICATION v1.0')
    for i,fn in enumerate([environment,dependencies,structure,syntax,imports,dataset,tests,distribution,models,keys,ollama,outputs,docs,git,security],1):
        print(f'\n=== {i}. {fn.__name__.upper()} ===')
        try: fn()
        except Exception as e: report(False,fn.__name__,type(e).__name__)
    print('\nSUMMARY:',dict(Counter(results)))
    print('No intentional inference calls. Checks do not measure completion percentage.')
    return int('FAIL' in results)

if __name__=='__main__':
    sys.exit(main())
