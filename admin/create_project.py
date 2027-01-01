"""One-title research project setup. Run on the owner's trusted administration host only."""
from __future__ import annotations
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import argparse
import base64
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import zipfile

from identity import ensure
from start import checked_environment, gh

ROOT = Path(__file__).resolve().parents[1]
BRANCH = 'research-cloud'
from relay import LABELS as FOLDERS, plan
SCOPE = 'https://www.googleapis.com/auth/drive.file'
FOLDER = 'application/vnd.google-apps.folder'


def check(ok, why):
    if not ok:
        raise RuntimeError(why)


def project_name(name):
    try:
        entry = plan(name)
    except ValueError as err:
        raise RuntimeError("Invalid or reserved project title") from err
    return entry['title'], entry['repo']


def check_repo(r, owner, oid, name):
    check(r['private'] and r['full_name']==owner+'/'+name and
          str(r['owner']['id'])==oid and not r['fork'] and not r['archived'],
          'Unexpected repository owner or visibility')


PARAMETERS = 'Dofiles/ResearchDemo/parameters.json'
PARAMETER_DIGEST = '81339a0df3ff4568749ca66d9307e8eb6c7f92fb664f61a882a3c838a9d73f83'


def synthetic_parameters():
    src = ROOT / PARAMETERS
    check(src.resolve() == src and src.is_file() and src.stat().st_size <= 4096,
          'Restore the original synthetic parameters')
    raw = src.read_bytes()
    check(sha256(raw).hexdigest() == PARAMETER_DIGEST,
          'Restore the original synthetic parameters with LF line endings')
    return raw


def placeholder():
    buf = BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        z.writestr(zipfile.ZipInfo('STATUS.txt'),b'Initialized. No analysis has been published yet.\n')
    return buf.getvalue()


def build_inputs():
    sys.path.insert(0,str(ROOT/'Dofiles'))
    from build_demo import build
    with tempfile.TemporaryDirectory() as folder:
        build(Path(folder))
        return {name:(Path(folder)/name).read_bytes() for name in ('demo.xlsx','demo.mat','demo.dta')}


def drive_session(email):
    import google.auth
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds,_ = google.auth.default(scopes=[SCOPE])
    check(isinstance(creds, Credentials),'Use personal Google OAuth credentials')
    drive = build('drive','v3',credentials=creds,cache_discovery=False)
    who = drive.about().get(fields='user(emailAddress)').execute()
    check(who['user']['emailAddress'].lower()==email.lower(),'Wrong Google Drive account')
    return drive


def seed_drive(drive, title, name, files, service, log):
    from googleapiclient.http import MediaIoBaseUpload
    def create(title, parent='root', payload=None):
        mime = FOLDER if payload is None else ('application/zip' if title=='Latest.zip'
                else ('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                      if title.endswith('.xlsx') else 'application/octet-stream'))
        args = {'body':{'name':title,'parents':[parent],'mimeType':mime},'fields':'id,parents,name,ownedByMe,sha256Checksum'}
        if payload is not None:
            args['media_body'] = MediaIoBaseUpload(BytesIO(payload),mimetype=mime,resumable=False)
        r = drive.files().create(**args).execute()
        check(r.get('ownedByMe') and r['name']==title and (parent=='root' or r['parents']==[parent]),
              'New Google Drive item not owned or wrong parent')
        if payload is not None:
            check(r['sha256Checksum']==sha256(payload).hexdigest(),'Uploaded sample mismatch')
        log('drive_item',r['id'])
        return r['id']

    root = create(title)
    folders = {k:create(k,root) for k in FOLDERS}
    for f in ('CN_BW','EN_CR'):
        create(f,folders['Figures'])
    ids = {key:create(key,folders['Raw_data'],raw) for key,raw in files.items()}
    latest = create('Latest.zip',folders['Results'],placeholder())
    for target,role in [(root,'reader'),(latest,'writer')]:
        p = drive.permissions().create(fileId=target,body={'type':'user','role':role,
                    'emailAddress':service},sendNotificationEmail=False,fields='role,emailAddress').execute()
        check(p['role']==role and p['emailAddress']==service,'Unexpected grant')
    return {'project_folder':root,'input_folder':folders['Raw_data'],
            'results_folder':folders['Results'],'latest_file':latest}, ids


def request_for(repo_id, ids, files):
    req = json.loads((ROOT/'Dofiles/demo.json').read_text())
    req['previous_zip'] = sha256(placeholder()).hexdigest()
    req['request_id'] = 'init-'+repo_id
    for f in req['files']:
        key = f['path'].split('/')[-1]
        f.update(id=ids[key],sha256=sha256(files[key]).hexdigest())
    return req


def run_project(args):
    title, name = project_name(args.title)
    if not args.apply:
        print(json.dumps({'title':title,'private_repo':name,'branch':BRANCH,
              'folders':FOLDERS,'inputs':'synthetic only','changes':0},ensure_ascii=False,indent=2))
        return
    cfg, ref = checked_environment(args.config)
    owner, oid = cfg['owner'], cfg['owner_id']
    base = 'repos/'+owner+'/'+cfg['template']
    check(name.casefold()!=cfg['template'].casefold(), 'Name matches the private template')
    params = synthetic_parameters()
    obj = gh(base + '/contents/' + PARAMETERS + '?ref=' + ref['sha'])
    check(obj['type'] == 'file' and obj['encoding'] == 'base64' and
          base64.b64decode(obj['content']) == params,
          'Restore original synthetic parameters on the reviewed main branch')
    drive = drive_session(cfg['email'])
    # Drive.file only sees files shared with the OAuth application.
    escaped = title.replace("'", "\\'")
    existing = drive.files().list(q=f"'root' in parents and name = '{escaped}' and trashed = false",
                                  pageSize=1, fields='files(id),incompleteSearch,nextPageToken').execute()
    check(not existing.get('files') and not existing.get('incompleteSearch') and
          not existing.get('nextPageToken'), 'Visible Drive name conflict or incomplete search')
    files = build_inputs()
    files['parameters.json'] = params
    state = Path(args.state).expanduser()
    check(ROOT not in (state.resolve(), *state.resolve().parents), 'Keep receipts outside the repository')
    state.mkdir(mode=0o700,parents=True,exist_ok=True)
    check(state.is_dir() and not state.is_symlink() and not (state.stat().st_mode & 0o077),
          'Use a private state directory with mode 0700')
    receipt = state/(oid+'-'+name.lower()+'.jsonl')
    with receipt.open('x',encoding='utf-8') as f:
        def log(key,value):
            f.write(json.dumps({key:value},ensure_ascii=False)+'\n')
            f.flush()
        log('template',ref['sha'])
        r=gh(base+'/generate',dict(owner=owner,name=name,private=True,include_all_branches=False))
        check_repo(r,owner,oid,name)
        rid=str(r['id'])
        log('repo',r['html_url'])
        check(re.fullmatch('[1-9][0-9]{0,19}',rid) and rid!=cfg['template_id'], 'Unexpected repository ID')
        path='repos/'+owner+'/'+name
        for _ in range(40):
            try:
                b=gh(path+'/branches/main')['commit']
                break
            except RuntimeError as e:
                if '404' not in str(e) and '409' not in str(e):
                    raise
                time.sleep(3)
        else:
            raise RuntimeError('Waiting for default branch')
        tree=b['commit']['tree']['sha']
        check(tree==ref['commit']['tree']['sha'],'Template tree mismatch')
        child=gh(path)
        check_repo(child,owner,oid,name)
        check(str(child['id'])==rid and child['default_branch']=='main','Generated repository changed')
        identity=ensure(cfg['project_id'],str(cfg['project_number']),owner,oid,name,rid)
        log('service',identity['service_account'])
        links,ids=seed_drive(drive,title,name,files,identity['service_account'],log)
        log('drive',links)
        config=dict(owner=owner,owner_id=oid,repo=name,repo_id=rid,provider=identity['provider'],
                    service_account=identity['service_account'],**links)
        req=request_for(rid,ids,files)
        log('parameter_file', ids['parameters.json'])
        log('parameter_sha256', sha256(files['parameters.json']).hexdigest())
        entries=[dict(path='Dofiles/'+k+'.json',mode='100644',type='blob',
                      content=json.dumps(v,indent=2)+'\n') for k,v in [('drive',config),('project_request',req)]]
        gh(path+'/git/refs',{'ref':'refs/heads/'+BRANCH,'sha':b['sha']})
        t=gh(path+'/git/trees',{'base_tree':tree,'tree':entries})
        c=gh(path+'/git/commits',{'message':'[drive-data] Verify synthetic inputs and publish first results',
                                  'parents':[b['sha']],'tree':t['sha']})
        log('commit',c['sha'])
        check(gh(path+'/branches/'+BRANCH)['commit']['sha']==b['sha'],'Concurrent branch change')
        update=path+'/git/refs/heads/'+BRANCH
        res=subprocess.run(['gh','api','--hostname','github.com','--method','PATCH',update,'--input','-'],
            input=json.dumps({'sha':c['sha'],'force':False}),text=True,capture_output=True,timeout=90)
        check(not res.returncode and json.loads(res.stdout)['object']['sha']==c['sha'],'Push not confirmed')
        for _ in range(180):
            runs=gh(path+'/actions/runs?event=push&head_sha='+c['sha'])['workflow_runs']
            runs=[row for row in runs if row['head_branch']==BRANCH and row['head_sha']==c['sha']
                  and row['event']=='push' and str(row['repository']['id'])==rid
                  and row['path']=='.github/workflows/reproduce.yml']
            check(len(runs)<=1,'Multiple candidate runs')
            if runs and runs[0]['status']=='completed':
                break
            time.sleep(10)
        else:
            raise RuntimeError('No completed run within 30 minutes. Inspect the receipt before continuing.')
        run=runs[0]
        log('run',run['html_url'])
        jobs=gh(path+'/actions/runs/'+str(run['id'])+'/jobs')['jobs']
        check(run['conclusion']=='success' and any(j['name']=='drive_data' and j['conclusion']=='success'
              and j['head_sha']==c['sha'] and j['run_id']==run['id'] and j['run_attempt']==run['run_attempt']
              for j in jobs),'Actual live job did not succeed')
        raw=drive.files().get_media(fileId=links['latest_file']).execute()
        check(0<len(raw)<=16*1024**2,'Invalid output size')
        check_output(raw,c['sha'],run['id'],req)
        archive=state/(rid+'-'+str(run['id'])+'.zip')
        with archive.open('xb') as out:
            out.write(raw)
        check(archive.read_bytes()==raw,'Archive check failed')
        log('local_archive',archive.name)
        log('verified_sha256',sha256(raw).hexdigest())
        print('VERIFIED',r['html_url'],run['html_url'],links['latest_file'])


def check_output(raw,commit,run_id,req):
    """Verify this template's synthetic first run, including both reporting formats."""
    sys.path.insert(0,str(ROOT/'Dofiles'))
    from project_report import checked, rows_for, workbook
    check(0 < len(raw) <= 16*1024**2, 'Invalid output size')
    with zipfile.ZipFile(BytesIO(raw)) as z:
        expected={'Tables/metrics.json','Tables/results.csv','Tables/results.xlsx'}
        check(len(z.namelist())==4 and set(z.namelist())==expected|{'Tables/SHA256SUMS'}
              and sum(x.file_size for x in z.infolist())<=20*1024**2,'Unexpected archive')
        for rec in z.read('Tables/SHA256SUMS').decode().splitlines():
            digest, path = rec.split('  ',1)
            check(path in expected and digest==sha256(z.read(path)).hexdigest(),'Result manifest mismatch')
            expected.remove(path)
        check(not expected,'Incomplete results')
        data=json.loads(z.read('Tables/metrics.json'))
        check(data['request_id']==req['request_id'] and data['commit']==commit and data['run_id']==str(run_id)
              and data['mode']==req['mode']=='compare'
              and data['tables']==[dict(rows=120,columns=4,missing=0,numeric=4)]*3
              and data['match'] is True and data['files']==[{'format':f['format'],'sha256':f['sha256']} for f in req['files']],
              'Request, commit, run or input mismatch')
        fit=data['fit']
        check(fit['n']==120 and fit['groups']==30 and abs(fit['ols']-0.3185284150156413)<1e-10 and
              abs(fit['intercept']-13.084284845324992)<1e-10 and
              abs(fit['fe']+0.3753472222222222)<1e-10,'Demo estimates differ')
        check(data==checked(req,{k:data[k] for k in ('tables','fit','match')},commit,run_id),
              'Unexpected metrics schema')
        rows=rows_for(data)
        buf=io.StringIO(newline='')
        csv.writer(buf).writerows(rows)
        check(z.read('Tables/results.csv')==buf.getvalue().encode('utf-8-sig'),'CSV differs from metrics')
        with zipfile.ZipFile(BytesIO(workbook(rows))) as expected_book, \
                zipfile.ZipFile(BytesIO(z.read('Tables/results.xlsx'))) as actual_book:
            check(sorted(actual_book.namelist())==sorted(expected_book.namelist()) and
                  all(actual_book.getinfo(k).file_size==expected_book.getinfo(k).file_size
                      and actual_book.read(k)==expected_book.read(k) for k in expected_book.namelist()),
                  'XLSX differs from metrics')


if __name__=='__main__':
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('title')
    cli.add_argument('--apply',action='store_true',help='Create resources after owner authorization')
    cli.add_argument('--config',default='~/.config/researchferry/owner.json')
    cli.add_argument('--state',default='~/.local/state/researchferry')
    args=cli.parse_args()
    try:
        run_project(args)
    except Exception as err:
        print('STOPPED',str(err) if isinstance(err,RuntimeError) else type(err).__name__,file=sys.stderr)
        print('Check the local receipt. Partial resources are preserved.',file=sys.stderr)
        raise SystemExit(1)
