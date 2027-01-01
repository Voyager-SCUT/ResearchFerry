"""Manage title-only requests and bind the new paper to the shared relay. No secrets or IAM commands."""
import hashlib
import json
import sys
from pathlib import Path
import re
import unicodedata
import zipfile
import argparse

BASE=Path(__file__).resolve().parents[1]
LABELS=['Literature', 'Manuscript', 'Appendix', 'Raw_data', 'Working_data', 'Dofiles', 'Figures', 'Tables', 'Results', 'Submission', 'Revision', 'Temp_files']
NAMES=['project.json','project_request.json','project_analysis.py']
FIELDS=['project_folder','input_folder','results_folder','latest_file']
DEMO_ALIASES={'researchdemo'}
def check(ok):
    if not ok:raise ValueError('Check identity, branch, folder ownership or checksum')
def load(path):
    sys.path.insert(0, str(BASE/'Dofiles'))
    from drive_bridge import load_json
    check(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=16384)
    return load_json(path.read_bytes())
def dump(d):
    return json.dumps(d,ensure_ascii=False,indent=2)+'\n'
def write(path,obj):
    with path.open('x',encoding='utf-8') as f:f.write(dump(obj))
def sha(data):
    return hashlib.sha256(data).hexdigest()
def rid(value):
    check(isinstance(value,str) and re.fullmatch('[1-9][0-9]{0,19}',value))
def ids(values):
    check(len(set(values))==len(values) and all(re.fullmatch('[a-zA-Z0-9_-]{10,128}',s) for s in values))
def plan(title):
    title=unicodedata.normalize('NFKC',title).strip()
    check(title.isprintable() and 0<len(title)<=126 and '/' not in title and chr(92) not in title)
    check(title.casefold() not in {'researchferry','admin','settings','.','..',*DEMO_ALIASES})
    repo=re.sub('[^a-zA-Z0-9_-]+','-',title).strip('-_')
    if repo!=title or len(repo)>72:
        repo=(repo[:50].rstrip('-_') or 'paper')+'-'+sha(title.encode())[:12]
    check(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,75}',repo))
    return dict(title=title,repo=repo,private=True,include_all_branches=False,
                folders=LABELS,figures=['CN_BW','EN_CR'],branch='research-cloud',seed='synthetic')

def seed(repo_id,root,out):
    rid(repo_id);ids([root])
    out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(BASE/"Dofiles"))
    from build_demo import build
    res=build(out)
    with zipfile.ZipFile(out/'Latest.zip','x') as z:
        z.writestr(zipfile.ZipInfo('STATUS.txt'),f'Unpublished sample for repository {repo_id} in {root}.\n'.encode())
    res['sha256']['Latest.zip']=sha((out/'Latest.zip').read_bytes())
    return res
def register(info,samples,out):
    meta=load(info)
    check(set(meta)=={'title','repo_id','files',*FIELDS})
    p=plan(meta['title'])
    r=meta['repo_id'];rid(r)
    paths=meta['files'];ids([meta[k] for k in FIELDS]+list(paths.values()))
    check(set(paths)=={'demo.xlsx','demo.dta','demo.mat'})
    doc=dict(title=p['title'],repo=p['repo'],repo_id=r,**{k:meta[k] for k in FIELDS})
    with zipfile.ZipFile(samples/'Latest.zip') as z:
        check(z.namelist()==['STATUS.txt'] and z.read('STATUS.txt')==f"Unpublished sample for repository {r} in {doc['project_folder']}.\n".encode())
    req=load(BASE/'Dofiles/demo.json')
    req.update(request_id='init-'+r,previous_zip=sha((samples/'Latest.zip').read_bytes()))
    for spec in req['files']:
        n=Path(spec['path']).name
        spec.update(id=paths[n],sha256=sha((samples/n).read_bytes()))
    out.mkdir(parents=True,exist_ok=False)
    write(out/NAMES[0],doc);write(out/NAMES[1],req)
    return dict(repo=p['repo'],request=req['request_id'])
def snapshot(src,repo_id,commit,out):
    rid(repo_id);check(re.fullmatch('[0-9a-f]{40}',commit))
    check(src.resolve()==src.absolute() and src.is_dir())
    for n in NAMES:
        fp=src/n
        check(fp.is_file() and not fp.is_symlink() and 0<fp.stat().st_size<=
              (1048576 if fp.suffix=='.py' else 16384))
    project=load(src/NAMES[0]);req=load(src/NAMES[1])
    check(set(project)=={'title','repo','repo_id',*FIELDS})
    spec=plan(project['title'])
    check(project['repo_id']==repo_id and project['repo']==spec['repo'])
    ids([project[k] for k in FIELDS]+[f['id'] for f in req['files']])
    check(req['request_id']=='init-'+repo_id or
          re.fullmatch('(init|run)-'+repo_id+'-[a-zA-Z0-9_-]+',req['request_id']))
    sys.path.insert(0, str(BASE/'Dofiles'))
    from project_io import validate_request
    validate_request(req)
    check(all('sha256' in f for f in req['files']))
    run=dict(repo_id=repo_id,repo_commit=commit,request_id=req['request_id'])
    for k,n in zip(('project_sha256','request_sha256','worker_sha256'),NAMES):
        f=src/n
        check(f.is_file() and not f.is_symlink() and 0<f.stat().st_size<=1048576)
        run[k]=sha(f.read_bytes())
    write(out,run)
    return run
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    ops=parser.add_subparsers(required=True)
    for func,params in [(plan,['title']),(seed,['repo_id','root','out']),(register,['info','samples','out']),(snapshot,['src','repo_id','commit','out'])]:
        c=ops.add_parser(func.__name__)
        for k in params:
            c.add_argument(k,type=Path if k in ('info','samples','src','out') else str)
        c.set_defaults(fn=func)
    opts=vars(parser.parse_args());func=opts.pop('fn')
    print(json.dumps(func(**opts),ensure_ascii=False))
