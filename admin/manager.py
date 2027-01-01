"""Owner-side private multi-paper provisioning. See MANAGER.md for activation and scope."""
import argparse
import base64
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unicodedata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / 'Dofiles')]
import relay
from create_project import check_output, synthetic_parameters, PARAMETERS
from drive_bridge import load_json
from drive_direct import validate_config

BRANCH = 'research-cloud'
FLOW = '.github/workflows/reproduce.yml'
FOLDER = 'application/vnd.google-apps.folder'
CFG = Path.home() / '.config' / 'researchferry' / 'manager.json'
MAX_ZIP = 16 * 1024**2
COMMIT = r'[a-f0-9]{40}'
META = 'id,name,parents,mimeType,ownedByMe,trashed,size,sha256Checksum'


class Stop(Exception):
    """Report safe operational errors only."""


def need(condition, msg):
    if not condition:
        raise Stop(msg)


def api(path, body=None, *, method=None, absent=False):
    """No user credential in argument lists, repository files or diagnostic output."""
    cmd = ['gh', 'api', '--hostname', 'github.com', path]
    if body is not None:
        cmd += ['--method', method or 'POST', '--input', '-']
    p = subprocess.run(cmd, input=json.dumps(body) if body is not None else '',
                       capture_output=True, text=True, timeout=120)
    if p.returncode:
        if absent and re.search(r'\bHTTP 404\b', p.stderr):
            return None
        raise Stop('GitHub request failed. Check access and any partial receipts before retrying.')
    return json.loads(p.stdout)


def account(host, repo=None):
    need(re.fullmatch(r'[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}', host)
         and host.split('/')[1] not in ('.', '..'), 'Use OWNER/HOST')
    user = api('user')
    own = host.split('/')[0]
    need(user['type'] == 'User' and own == user['login'], 'Wrong GitHub owner')
    data = repo if repo else api('repos/' + host)
    need(data['private'] is True and not data['fork'] and not data['archived']
         and data['full_name'] == host and data['owner']['id'] == user['id']
         and data['default_branch'] == 'main', 'Expected a private personal repository')
    return data


def head(base, branch=BRANCH):
    item = api(base + '/branches/' + branch)['commit']
    return item['sha'], item['commit']['tree']['sha']


def blob(base, commit, path):
    obj = api(base + '/contents/' + path + '?ref=' + commit)
    need(obj['type'] == 'file' and obj['encoding'] == 'base64' and obj['path'] == path
         and 0 < obj['size'] <= 1024**2, 'Invalid file in reviewed commit')
    raw = base64.b64decode(obj['content'])
    need(len(raw) == obj['size'], 'Incomplete source')
    return raw


def tree(base, oid):
    results = api(base + '/git/trees/' + oid + '?recursive=1')
    need(not results['truncated'], 'Incomplete tree')
    return {e['path']: [e['mode'], e['sha']] for e in results['tree'] if e['type'] != 'tree'}


def push(base, previous, files, title):
    before, old_tree = previous
    changes = [dict(path=p, mode='100644', type='blob', content=v.decode('utf-8'))
               for p, v in files.items()]
    after_tree = api(base + '/git/trees', dict(base_tree=old_tree, tree=changes))['sha']
    new = api(base + '/git/commits', dict(message=title, parents=[before], tree=after_tree))['sha']
    need(head(base) == previous, 'Branch advanced. Stop and inspect.')
    ref = api(base + '/git/refs/heads/' + BRANCH, dict(sha=new, force=False), method='PATCH')
    need(ref['object']['sha'] == new and head(base)[0] == new, 'Push unconfirmed')
    return new, after_tree


def finish(base, host, commit, job):
    for _ in range(180):
        runs = api(base + '/actions/runs?event=push&head_sha=' + commit)['workflow_runs']
        rows = [r for r in runs if r['path'] == FLOW and r['head_branch'] == BRANCH]
        need(len(rows) <= 1, 'Ambiguous run')
        if rows and rows[0]['status'] == 'completed':
            run = rows[0]
            break
        time.sleep(10)
    else:
        raise Stop('No completed run in 30 minutes. Inspect the recorded commit.')
    need(run['head_sha'] == commit and run['event'] == 'push' and run['repository']['id'] == host['id']
         and run['conclusion'] == 'success' and run['actor']['id'] == host['owner']['id']
         and run['triggering_actor']['id'] == host['owner']['id'], 'Unconfirmed run or trigger')
    path = base + f"/actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs"
    jobs = [j for j in api(path)['jobs'] if j['name'] == job]
    need(len(jobs) == 1 and jobs[0]['head_sha'] == commit
         and jobs[0]['run_id'] == run['id'] and jobs[0]['run_attempt'] == run['run_attempt']
         and jobs[0]['status'] == 'completed' and jobs[0]['conclusion'] == 'success',
         'Required job failed or skipped')
    return run['id']


def normalized(name):
    return unicodedata.normalize('NFKC', name).strip().casefold()


class Drive:
    """Operate only on a dedicated, app-created hierarchy in the owner's My Drive."""
    def __init__(self, email):
        import google.auth
        from googleapiclient.discovery import build
        creds, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/drive.file'])
        need(not getattr(creds, 'service_account_email', None), 'Sign in as the Drive owner')
        self.drive = build('drive', 'v3', credentials=creds, cache_discovery=False)
        me = self.drive.about().get(fields='user(emailAddress)').execute()['user']['emailAddress']
        need(email.casefold() == me.casefold(), 'Wrong Drive user')
        self.owner = me.casefold()

    def unique(self, parent, name):
        page = None
        while True:
            res = self.drive.files().list(q=f"'{parent}' in parents and trashed = false", spaces='drive',
                         pageToken=page, pageSize=1000, fields='files(name),nextPageToken,incompleteSearch').execute()
            need(not res.get('incompleteSearch') and all(normalized(x['name']) != normalized(name)
                 for x in res.get('files', [])), 'Duplicate folder or file, or incomplete Drive search')
            page = res.get('nextPageToken')
            if not page:
                return

    def inspect(self, fid, name, parent, kind, service=None, role='reader'):
        relay.ids([fid])
        f = self.drive.files().get(fileId=fid, fields=META).execute()
        need(f['ownedByMe'] and not f['trashed'] and f['id'] == fid and f['name'] == name
             and f['mimeType'] == kind and (parent == 'root' or f['parents'] == [parent]),
             'Incorrect item, location or ownership')
        if parent == 'root':
            # The Drive API resolves "root" to an opaque parent ID. Confirm membership
            # with the app's existing drive.file scope, without reading the root object.
            need(re.fullmatch(r'ResearchFerry-Papers-[1-9][0-9]*', name), 'Unexpected home name')
            hits = self.drive.files().list(q=f"'root' in parents and name = '{name}' and trashed = false",
                    spaces='drive', pageSize=2, fields='files(id),nextPageToken,incompleteSearch').execute()
            need(not hits.get('incompleteSearch') and not hits.get('nextPageToken')
                 and hits.get('files') == [{'id': fid}], 'Home moved or ambiguous in My Drive')
        acl = self.drive.permissions().list(fileId=fid,
                fields='nextPageToken,permissions(type,role,emailAddress)').execute()
        expected = {(self.owner, 'owner')}
        if service:
            expected.add((service.casefold(), role))
        rows = acl['permissions']
        need(not acl.get('nextPageToken') and len(rows) == len(expected)
             and all(p['type'] == 'user' for p in rows)
             and {(p['emailAddress'].casefold(), p['role']) for p in rows} == expected,
             'Unexpected Drive access. Inspect inherited and direct permissions.')
        return f

    def put(self, parent, name, content=None):
        if content is None:
            mime = FOLDER
            attrs = {}
        else:
            from googleapiclient.http import MediaIoBaseUpload
            mime = ('application/zip' if name.endswith('.zip') else
                    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                    if name.endswith('.xlsx') else 'application/octet-stream')
            attrs = {'media_body': MediaIoBaseUpload(io.BytesIO(content), mimetype=mime)}
        f = self.drive.files().create(body=dict(parents=[parent], name=name, mimeType=mime),
                                     fields=META, **attrs).execute()
        need(f['ownedByMe'] and f['name'] == name and f['mimeType'] == mime
             and (parent == 'root' or f['parents'] == [parent])
             and (content is None or f['sha256Checksum'] == relay.sha(content)),
             'Wrong newly created Drive object')
        relay.ids([f['id']])
        return f['id']

    def grant(self, fid, service, role):
        result = self.drive.permissions().create(fileId=fid, sendNotificationEmail=False,
            body=dict(type='user', emailAddress=service, role=role), fields='role,emailAddress').execute()
        need(result['emailAddress'].casefold() == service.casefold() and result['role'] == role,
             'Grant rejected')

    def read_zip(self, fid, name, parent, service, role):
        meta = self.inspect(fid, name, parent, 'application/zip', service, role)
        need(0 < int(meta['size']) <= MAX_ZIP, 'Unexpected ZIP size')
        raw = self.drive.files().get_media(fileId=fid).execute()
        need(relay.sha(raw) == meta['sha256Checksum'] and len(raw) == int(meta['size']),
             'ZIP changed while reading')
        return raw


def preflight(host, expected_main, cloud=None):
    """Review both heads once. Subsequent runs allow only project registry deltas."""
    need(re.fullmatch(COMMIT, expected_main), 'Supply the full reviewed main commit')
    owner, host_name = host.split('/')
    repo = account(host)
    need(repo['is_template'], 'Enable Template repository on the private host')
    base = 'repos/' + host
    main, current = head(base, 'main'), head(base)
    need(main[0] == expected_main and (cloud is None or current[0] == cloud),
         'A reviewed commit changed')
    try:
        params = synthetic_parameters()
    except RuntimeError as exc:
        raise Stop(str(exc)) from None
    need(blob(base, main[0], PARAMETERS) == params,
         'Restore original synthetic parameters on the reviewed main branch')
    main_tree = tree(base, main[1])
    forbidden = {'Dofiles/project.json', 'Dofiles/manager_run.json', 'Dofiles/manager_audit.json',
                 'Dofiles/demo_run.json', 'Dofiles/manager_retired.json'}
    need(not forbidden.intersection(main_tree)
         and not any(p.startswith(('Dofiles/papers/', 'Dofiles/independent/')) for p in main_tree)
         and load_json(blob(base, main[0], 'Dofiles/drive.json')) == {}
         and main_tree['Dofiles/project_request.json'] == main_tree['Dofiles/demo.json']
         and not any(p.split('/')[0] in set(relay.LABELS) - {'Dofiles'}
                     and not p.endswith('/.gitkeep') for p in main_tree)
         and main_tree['Dofiles/managed.py']
         and main_tree['Dofiles/audit_managed.py'], 'Main must be an empty approved template')
    active = tree(base, current[1])
    need(active[FLOW] == main_tree[FLOW]
         and blob(base, main[0], FLOW) == (ROOT / FLOW).read_bytes()
         and blob(base, main[0], 'Dofiles/project_analysis.py') ==
         (ROOT / 'Dofiles/project_analysis.py').read_bytes(), 'Review the local and remote template versions')
    cfg = load_json(blob(base, current[0], 'Dofiles/drive.json'))
    validate_config(cfg)
    need(cfg['owner'] == owner and cfg['repo'] == host_name and cfg['repo_id'] == str(repo['id'])
         and cfg['owner_id'] == str(repo['owner']['id']), 'Misbound host credentials')
    changing = {'Dofiles/manager_run.json', 'Dofiles/manager_audit.json', 'Dofiles/demo_run.json'}
    pinned = sorted((p, ref) for p, ref in active.items()
                    if not p.startswith('Dofiles/papers/') and p not in changing)
    runs = api(base + '/actions/runs?branch=' + BRANCH + '&per_page=100')['workflow_runs']
    need(all(r['status'] == 'completed' for r in runs), 'Host is busy. Let the current run finish.')
    binding = dict(host=host, host_id=repo['id'], owner_id=repo['owner']['id'], main=main[0],
                   fingerprint=relay.sha(json.dumps(pinned).encode()), service=cfg['service_account'])
    return binding, repo, main, current, active, params


def initialize(args, path):
    binding, *_ = preflight(args.host, args.main, args.cloud)
    need(re.fullmatch(r'[^@\s]+@[^@\s]+', args.email), 'Expected the owner email')
    drive = Drive(args.email)
    home = 'ResearchFerry-Papers-' + str(binding['host_id'])
    need(not path.exists() and not path.is_symlink(), 'Config exists. Do not reset existing access.')
    drive.unique('root', home)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as out:
        fid = drive.put('root', home)
        drive.inspect(fid, home, 'root', FOLDER)
        out.write(relay.dump(dict(**binding, email=args.email, home=fid)))
    return dict(status='HOST_READY', host=args.host)


def new_paper(host_path, owner, name, main, log):
    created = api(host_path + '/generate',
                  dict(owner=owner, name=name, private=True, include_all_branches=False))
    project = owner + '/' + name
    account(project, created)
    rid = str(created['id'])
    relay.rid(rid)
    log('paper', {'slug': project, 'repo_id': rid})
    path = 'repos/' + project
    for _ in range(40):
        try:
            start = head(path, 'main')
            break
        except Stop:
            time.sleep(3)
    else:
        raise Stop('New repository not ready')
    need(start[1] == main[1], 'Generated repository differs from the reviewed template')
    api(path + '/git/refs', dict(ref='refs/heads/' + BRANCH, sha=start[0]))
    return path, rid, start


def seed(drive, root, info, rid, service, folder, log, params):
    title = info['title']
    project = drive.put(root, title)
    log('drive_project', project)
    drive.inspect(project, title, root, FOLDER)
    sub = {k: drive.put(project, k) for k in info['folders']}
    for k in info['figures']:
        drive.put(sub['Figures'], k)
    samples = folder / 'samples'
    relay.seed(rid, project, samples)
    files = {n: drive.put(sub['Raw_data'], n, (samples / n).read_bytes())
             for n in ('demo.xlsx', 'demo.dta', 'demo.mat')}
    log('parameters', drive.put(sub['Raw_data'], 'parameters.json', params))
    latest = drive.put(sub['Results'], 'Latest.zip', (samples / 'Latest.zip').read_bytes())
    meta = dict(repo_id=rid, title=title, files=files, project_folder=project,
                input_folder=sub['Raw_data'], results_folder=sub['Results'], latest_file=latest)
    log('registration', meta)
    relay.write(folder / 'info.json', meta)
    relay.register(folder / 'info.json', samples, folder / 'project')
    drive.grant(project, service, 'reader')
    drive.grant(latest, service, 'writer')
    drive.inspect(project, title, root, FOLDER, service)
    for k in ('Raw_data', 'Results'):
        drive.inspect(sub[k], k, project, FOLDER, service)
    drive.inspect(latest, 'Latest.zip', sub['Results'], 'application/zip', service, 'writer')
    return meta


def snapshot(child, rid, start, folder, log):
    src = folder / 'project'
    files = {'Dofiles/' + n: (src / n).read_bytes() for n in relay.NAMES[:2]}
    commit, _ = push(child, start, files, 'Register a synthetic private research project')
    log('source_commit', commit)
    patch = {}
    for key in relay.NAMES:
        file = 'Dofiles/' + key
        raw = blob(child, commit, file)
        need(raw == (files[file] if file in files else (ROOT / file).read_bytes()),
             'Unexpected paper bytes')
        (src / key).write_bytes(raw)
        patch[f'Dofiles/papers/{rid}/{key}'] = raw
    relay.snapshot(src, rid, commit, folder / 'manager_run.json')
    patch['Dofiles/manager_run.json'] = (folder / 'manager_run.json').read_bytes()
    return patch, relay.load(src / 'project_request.json')


def initialize_run(cfg, repo, current, drive, meta, patch, req, log):
    host = 'repos/' + cfg['host']
    service = cfg['service']
    run_ref = push(host, current, patch, '[paper-run] ' + req['request_id'])
    log('panel_commit', run_ref[0])
    run_id = finish(host, repo, run_ref[0], 'managed_paper')
    log('panel_run', run_id)
    results = meta['results_folder']
    raw = drive.read_zip(meta['latest_file'], 'Latest.zip', results, service, 'writer')
    check_output(raw, run_ref[0], run_id, req)
    title = relay.plan(meta['title'])['repo'] + '-Run-' + str(run_id) + '.zip'
    drive.unique(results, title)
    archive = drive.put(results, title, raw)
    log('archive', archive)
    need(archive != meta['latest_file'] and
         drive.read_zip(archive, title, results, service, 'reader') == raw, 'Archive differs')
    audit = dict(request_id=req['request_id'], commit=run_ref[0], run_id=str(run_id),
                 archive_id=archive, sha256=relay.sha(raw))
    proof = {'Dofiles/manager_audit.json': relay.dump(audit).encode()}
    audit_commit, _ = push(host, run_ref, proof, '[paper-audit] ' + req['request_id'])
    log('audit_commit', audit_commit)
    audit_id = finish(host, repo, audit_commit, 'audit_paper')
    log('audit_run', audit_id)
    return dict(status='MANAGED_PROJECT_VERIFIED', paper_id=meta['repo_id'], host=cfg['host'],
                commit=run_ref[0], panel_run=run_id, audit_run=audit_id, sha256=relay.sha(raw))


def create(info, path):
    cfg = relay.load(path)
    binding, repo, main, current, active, params = preflight(cfg['host'], cfg['main'])
    need(all(binding[k] == cfg[k] for k in binding), 'Host binding changed. Review it first.')
    base = 'repos/' + cfg['host']
    name = info['repo']
    owner = cfg['host'].split('/')[0]
    need(api('repos/' + owner + '/' + name, absent=True) is None, 'Repository already exists')
    for key in active:
        if re.fullmatch('Dofiles/papers/[1-9][0-9]*/project[.]json', key):
            item = load_json(blob(base, current[0], key))
            need(normalized(item['title']) != normalized(info['title'])
                 and normalized(item['repo']) != normalized(name), 'Existing registration')
    drive = Drive(cfg['email'])
    drive.inspect(cfg['home'], 'ResearchFerry-Papers-' + str(cfg['host_id']), 'root', FOLDER)
    drive.unique(cfg['home'], info['title'])
    state = path.parent / ('managed-' + str(cfg['host_id']) + '-' + name.lower() + '.jsonl')
    need(not state.exists() and not state.is_symlink(), 'Inspect the previous receipt before proceeding')
    with state.open('x', encoding='utf-8') as out, tempfile.TemporaryDirectory() as tmp:
        def log(key, value):
            out.write(json.dumps({key: value}, ensure_ascii=False) + '\n')
            out.flush()
        log('template_commit', cfg['main'])
        child, rid, start = new_paper(base, owner, name, main, log)
        need(not any(k.startswith('Dofiles/papers/' + rid + '/') for k in active), 'Duplicate ID')
        folder = Path(tmp).resolve()
        meta = seed(drive, cfg['home'], info, rid, cfg['service'], folder, log, params)
        patch, req = snapshot(child, rid, start, folder, log)
        result = initialize_run(cfg, repo, current, drive, meta, patch, req, log)
        log('complete', result)
        return result


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    ops = cli.add_subparsers(dest='cmd', required=True)
    for cmd in ['plan', 'init', 'create']:
        sub = ops.add_parser(cmd)
        if cmd == 'init':
            sub.add_argument('host')
            for key in ('email', 'main', 'cloud'):
                sub.add_argument('--' + key, required=True)
        else:
            sub.add_argument('title')
        if cmd != 'plan':
            sub.add_argument('--apply', action='store_true')
            sub.add_argument('--config', type=Path, default=CFG)
    args = cli.parse_args(argv)
    if args.cmd == 'plan' or not args.apply:
        return {'changes': 0, 'offline_only': True, 'plan': relay.plan(args.title)
                if args.cmd != 'init' else {'host': args.host, 'operation': 'initialize'}}
    config = args.config.expanduser().absolute()
    need(config.resolve() == config and ROOT not in config.parents and config != ROOT,
         'Choose an external config path with no symlinks')
    return initialize(args, config) if args.cmd == 'init' else create(relay.plan(args.title), config)


if __name__ == '__main__':
    os.umask(0o077)
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=2))
    except Exception as exc:
        print('STOPPED:', str(exc) if isinstance(exc, Stop) else type(exc).__name__,
              'Inspect the private receipt. No automatic deletion or retry.', file=sys.stderr)
        sys.exit(1)
