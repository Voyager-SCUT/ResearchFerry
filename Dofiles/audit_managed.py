"""Inspect the current paper receipt with a Drive read-only token. No worker is executed."""
import io
import re
import zipfile
from pathlib import Path

from drive_bridge import load_json
from drive_direct import API, DRIVE_ID, request, require, token_for
from managed import load_job, read
from project_io import check_root, describe, destination, digest, MAX_OUTPUT
from project_report import pack

def main(here=Path(__file__).resolve().parent):
    cfg,req,worker,run=load_job(here)
    reg=load_json(read(worker.parent/'project.json'))
    proof=load_json(read(here/'manager_audit.json'))
    require(isinstance(proof,dict) and all(isinstance(x,str) for x in proof.values())
            and set(proof)=={'request_id','commit','run_id','archive_id','sha256'}
            and req['request_id']==proof['request_id']
            and re.fullmatch('[0-9a-f]{40}',proof['commit'])
            and re.fullmatch('[0-9a-f]{64}',proof['sha256'])
            and re.fullmatch(r'[1-9][0-9]{0,19}',proof['run_id'])
            and re.fullmatch(DRIVE_ID,proof['archive_id']), 'Invalid audit record')
    ro=token_for(cfg,False)
    check_root(cfg,ro)
    current=destination(cfg,ro)
    archive=describe(proof['archive_id'],ro)
    require(archive['id']!=current['id'] and archive['parents']==[cfg['results_folder']]
            and archive['name']==reg['repo']+'-Run-'+proof['run_id']+'.zip'
            and archive['capabilities']['canDownload'] is True
            and archive['mimeType']=='application/zip' and archive['capabilities']['canEdit'] is False,
            'Unexpected archive or permission')
    for item in (current,archive):
        require(item['sha256Checksum']==proof['sha256'] and 0<int(item['size'])<=MAX_OUTPUT,'Receipt mismatch')
        raw=request(API+item['id']+'?alt=media',ro,limit=MAX_OUTPUT)
        require(digest(raw)==proof['sha256'] and len(raw)==int(item['size']),'Unexpected Drive version')
    print('BOTH_DRIVE_VERSIONS_VERIFIED',proof['sha256'],flush=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as report:
        require(len(report.infolist())==4 and sum(x.file_size for x in report.infolist())<=20*1024**2,'Invalid archive')
        m=load_json(report.read('Tables/metrics.json'))
        parts={k:m[k] for k in ['fit','tables','match']}
        with zipfile.ZipFile(io.BytesIO(pack(req,parts,proof['commit'],proof['run_id']))) as ref:
            require(sorted(report.namelist())==sorted(ref.namelist()),'Unexpected entries')
            for name in ('Tables/metrics.json','Tables/results.csv'):
                require(report.read(name)==ref.read(name),'Request, aggregate, input or provenance mismatch')
            key='Tables/results.xlsx'
            with zipfile.ZipFile(io.BytesIO(report.read(key))) as a,zipfile.ZipFile(io.BytesIO(ref.read(key))) as b:
                require(sorted(a.namelist())==sorted(b.namelist()) and all(
                    a.getinfo(k).file_size==b.getinfo(k).file_size and a.read(k)==b.read(k) for k in b.namelist()),
                    'Incorrect XLSX content')
        names=set(report.namelist())-{'Tables/SHA256SUMS'}
        lines=report.read('Tables/SHA256SUMS').decode().splitlines()
        require(len(lines)==3 and set(lines)=={digest(report.read(k))+'  '+k for k in names}
                and report.testzip() is None,'Manifest or CRC failure')
        print('PAPER_TABLES_VERIFIED',run['repo_id'],run['repo_commit'],m['run_id'],m['commit'],flush=True)
        if req['request_id'].startswith('init-'):
            fit=m['fit']
            require(m['mode']=='compare' and m['match'] is True and m['tables']==[
                    dict(rows=120,columns=4,numeric=4,missing=0)]*3
                    and fit['n']==120 and fit['groups']==30 and abs(fit['ols']-9775/30688)<1e-12
                    and abs(fit['fe']+1081/2880)<1e-12 and abs(fit['intercept']-3011479/230160)<1e-12,
                    'Independent reference mismatch')
            print('SYNTHETIC_ESTIMATES_VERIFIED',fit['n'],fit['groups'],round(fit['ols'],9),round(fit['fe'],9))

if __name__=='__main__':
    try:
        main()
    except Exception:
        raise SystemExit('Paper audit failed. Check the latest file, archive and receipt.') from None
