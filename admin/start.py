"""Configure one private template identity from an external, owner-approved configuration."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import identity

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = '~/.config/researchferry/owner.json'
LABEL = 'research-ferry'
FIELDS = {'owner','owner_id','template','template_id','reviewed_main_sha','email',
          'project_id','project_number'}


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def gh(path, body=None):
    args = ['gh', 'api', '--hostname', 'github.com', path]
    if body is not None:
        args += ['--method', 'POST', '--input', '-']
    result = subprocess.run(args, input=json.dumps(body) if body is not None else '',
                            capture_output=True, text=True, timeout=90)
    if result.returncode:
        code = re.search(r'HTTP (\d{3})', result.stderr)
        raise RuntimeError('GitHub ' + (code[0] if code else 'request failed'))
    return json.loads(result.stdout)


def gcloud(*parts):
    result = subprocess.run(["gcloud", "--quiet", "--verbosity=error", *parts, "--format=json"],
                            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=240)
    if result.returncode:
        status = re.search(r"\b(PERMISSION_DENIED|INVALID_ARGUMENT|RESOURCE_EXHAUSTED|"
                           r"FAILED_PRECONDITION|UNAUTHENTICATED|NOT_FOUND|ALREADY_EXISTS|"
                           r"SERVICE_DISABLED|UNAVAILABLE)\b", result.stderr)
        raise RuntimeError("gcloud " + " ".join(parts[:2]) + " " +
                           (status[0] if status else "exit=" + str(result.returncode)))
    return json.loads(result.stdout) if result.stdout.strip() else None


def read_config(path, creating=False):
    sys.path.insert(0, str(ROOT/'Dofiles'))
    from drive_bridge import load_json
    source = Path(path).expanduser()
    require(ROOT not in source.resolve().parents and source.is_file() and not source.is_symlink()
            and 0 < source.stat().st_size <= 16384, 'Use a private configuration outside the checkout')
    cfg = load_json(source.read_bytes())
    require(isinstance(cfg,dict) and set(cfg)==FIELDS and all(
        isinstance(x,str) and x.isprintable() and x.strip()==x for x in cfg.values()),
        'Use the owner.example.json fields, all as strings')
    require(re.fullmatch('[0-9a-f]{40}', cfg['reviewed_main_sha']) and
            re.fullmatch(r'[^@\s]+@[^@\s]+', cfg['email']), 'Confirm reviewed commit and Google account')
    require((cfg['project_number']=='NEW') == creating, 'Check project_number and --create-cloud')
    identity.plan(cfg['project_id'], '1' if creating else cfg['project_number'], cfg['owner'],
                  cfg['owner_id'], cfg['template'], cfg['template_id'])
    return cfg


def checked_environment(config, *, creating=False):
    """Read-only account and pin checks. Do not infer identity from local git settings."""
    cfg = read_config(config, creating)
    owner, oid, name = cfg['owner'], cfg['owner_id'], cfg['template']
    me = gh('user')
    require((me['login'], str(me['id']), me['type']) == (owner, oid, 'User'), 'Wrong GitHub account')
    base = 'repos/'+owner+'/'+name
    repo = gh(base)
    require(repo['private'] is True and repo['full_name']==owner+'/'+name and
            str(repo['owner']['id'])==oid and not repo['fork'] and not repo['archived']
            and repo['is_template'] and repo['default_branch']=='main'
            and str(repo['id'])==cfg['template_id'], 'Check the private template and numeric IDs')
    ref = gh(base+'/branches/main')['commit']
    require(ref['sha']==cfg['reviewed_main_sha'], 'Review and pin the new main commit first')
    actor = gcloud('auth','list','--filter=status:ACTIVE')
    require(len(actor)==1 and actor[0]['account'].lower()==cfg['email'].lower(), 'Wrong gcloud account')
    if not creating:
        cloud = gcloud('projects','describe',cfg['project_id'])
        require(cloud.get('projectId')==cfg['project_id'] and
                str(cloud.get('projectNumber'))==cfg['project_number'] and
                cloud.get('lifecycleState')=='ACTIVE' and
                cloud.get('labels',{}).get(LABEL)=='template-'+cfg['template_id'],
                'Check dedicated project ID, number, active state and research-ferry label')
    return cfg, ref


def initialize(args):
    if not args.apply:
        print('PREVIEW only. No accounts contacted. With --apply, configure the private template'
              ' identity or explicitly request a separate Cloud project with --create-cloud.')
        return
    cfg, _ = checked_environment(args.config, creating=args.create_cloud)
    project = cfg['project_id']
    if args.create_cloud:
        # Creation is an explicit, separate operation. Never link billing accounts.
        marker = 'template-'+cfg['template_id']
        gcloud('projects','create',project,'--name=ResearchFerry','--labels='+LABEL+'='+marker)
        data = gcloud('projects','describe',project)
        require(data.get('projectId')==project and data.get('labels',{}).get(LABEL)==marker
                and data['lifecycleState']=='ACTIVE', 'Check newly created project before continuing')
        print('PROJECT_CREATED. Review billing and API access. Replace NEW in your local config with',
              str(data['projectNumber']))
        return
    def enabled():
        return {x['config']['name'] for x in gcloud('services','list','--enabled','--project='+project)}
    missing = identity._APIS-enabled()
    if missing:
        gcloud('services','enable',*sorted(missing),'--project='+project)
        for delay in (2,5,10,20,30):
            if identity._APIS<=enabled():
                break
            time.sleep(delay)
        require(identity._APIS<=enabled(), 'APIs pending. Check their status before retrying')
    result = identity.ensure(project,cfg['project_number'],cfg['owner'],cfg['owner_id'],
                             cfg['template'],cfg['template_id'])
    print('IDENTITY_READY', result['service_account'])
    print('Use the offline helper for Drive folder IDs and permissions. No paper run was started.')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--config',default=DEFAULT)
    parser.add_argument('--create-cloud',action='store_true',
                        help='Create only the named new project. Require project_number NEW and --apply')
    try:
        initialize(parser.parse_args())
    except Exception as e:
        print('STOPPED', str(e) if isinstance(e,RuntimeError) else type(e).__name__, file=sys.stderr)
        raise SystemExit(1)
