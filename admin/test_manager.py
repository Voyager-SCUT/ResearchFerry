"""Offline provisioning and receipt checks. No network, credentials or external writes."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manager as m
import managed
from build_demo import panel, reference
from project_report import pack

HOME = 'FixtureOwner/PaperHub'
HOST = dict(id=90, owner={'id': 16}, full_name=HOME, private=True, fork=False,
            archived=False, is_template=True, default_branch='main')
SERVICE = 'paper-90@fake-test-01.iam.gserviceaccount.com'
BINDING = dict(host=HOME, owner_id=16, host_id=90, main='a'*40, fingerprint='0'*64, service=SERVICE)
CFG = dict(owner='FixtureOwner', owner_id='16', repo='PaperHub', repo_id='90',
           project_folder='mock_folder_master', input_folder='mock_folder_input',
           results_folder='mock_folder_output', latest_file='mock_file_archive',
           provider='projects/123/locations/global/workloadIdentityPools/paper-90/providers/github-90',
           service_account=SERVICE)
MAIN = ('a'*40, 'b'*40)
CLOUD = ('c'*40, 'd'*40)


class FakeDrive:
    def __init__(self):
        self.files = {}
        self.roles = {}

    def put(self, parent, name, content=None):
        fid = 'fixture_file_' + str(len(self.files))
        self.files[fid] = (parent, name, content)
        return fid

    def unique(self, parent, name):
        m.need((parent, name) not in [v[:2] for v in self.files.values()], 'Duplicate Drive name')

    def inspect(self, fid, name, parent, kind, service=None, role='reader'):
        m.need(self.files[fid][:2] == (parent, name), 'Wrong folder')
        if service:
            m.need(self.roles.get(fid, (SERVICE, 'reader')) == (service, role), 'Wrong grant')

    def read_zip(self, fid, name, parent, service, role):
        self.inspect(fid, name, parent, 'application/zip', service, role)
        return self.files[fid][-1]

    def grant(self, fid, service, role):
        self.roles[fid] = service, role


class TestManager(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root / 'manager.json'
        self.drive = FakeDrive()
        self.hub = self.root / 'Dofiles'
        self.hub.mkdir()
        m.relay.write(self.hub / 'drive.json', CFG)
        self.calls = []
        self.reg = {}
        for name, handler in [('api', Mock(return_value=None)), ('Drive', Mock(return_value=self.drive)),
                              ('preflight', Mock(return_value=(BINDING, HOST, MAIN, CLOUD, {}, m.synthetic_parameters()))),
                              ('new_paper', self.child), ('blob', self.blob), ('push', self.push),
                              ('finish', self.finish)]:
            p = patch.object(m, name, handler)
            p.start()
            self.addCleanup(p.stop)

    def init(self):
        return m.main(['init', HOME, '--main', MAIN[0], '--cloud', CLOUD[0],
                       '--email', 'user@example.invalid', '--config', str(self.path), '--apply'])

    def create(self, title):
        return m.main(['create', title, '--apply', '--config', str(self.path)])

    def child(self, base, owner, name, main, log):
        self.assertEqual(main, MAIN)
        return 'repos/' + owner + '/' + name, str(100 + len(self.calls)), MAIN

    def blob(self, base, commit, path):
        if path.endswith('.py'):
            return (m.ROOT / path).read_bytes()
        return self.reg[path]

    def push(self, base, previous, files, title):
        if '[paper-run]' in title or '[paper-audit]' in title:
            self.assertEqual(base, 'repos/' + HOME)
            for name, data in files.items():
                dest = self.root / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            if title.startswith('[paper-run]'):
                managed.check_changes(self.hub, list(files))
                self.assertEqual(len(files), 4)
                self.assertEqual(previous, CLOUD)
            else:
                self.assertEqual(list(files), ['Dofiles/manager_audit.json'])
        else:
            self.reg = files
        self.calls.append(title)
        return f'{len(self.calls):040x}', 'e'*40

    def finish(self, base, host, commit, job):
        self.assertEqual(host, HOST)
        cfg, req, _, run = managed.load_job(self.hub)
        item = cfg['latest_file']
        parent, name, raw = self.drive.files[item]
        if job == 'managed_paper':
            self.assertEqual(m.relay.sha(raw), req['previous_zip'])
            self.assertEqual(run['request_id'], req['request_id'])
            metrics = dict(fit=reference(panel()), match=True,
                           tables=[dict(rows=120, columns=4, missing=0, numeric=4)] * 3)
            self.drive.files[item] = parent, name, pack(req, metrics, commit, len(self.calls))
        else:
            self.assertEqual(job, 'audit_paper')
            proof = m.relay.load(self.hub / 'manager_audit.json')
            self.assertEqual(proof['sha256'], m.relay.sha(raw))
            self.assertEqual(self.drive.files[proof['archive_id']][2], raw)
        return len(self.calls)

    def test_two_managed_papers(self):
        self.assertEqual(self.init()['status'], 'HOST_READY')
        one = self.create('First')
        two = self.create('第二篇论文')
        self.assertEqual(two['status'], 'MANAGED_PROJECT_VERIFIED')
        self.assertNotEqual(one['paper_id'], two['paper_id'])
        self.assertNotEqual(one['sha256'], two['sha256'])
        self.assertEqual(len(self.drive.files), 1 + 2 * (1 + 12 + 2 + 4 + 2))
        self.assertEqual([r for _, r in self.drive.roles.values()], ['reader', 'writer']*2)
        self.assertEqual(len(list(self.hub.glob('papers/*/project.json'))), 2)
        with self.assertRaises(m.Stop):
            self.create('First')
        self.assertEqual(len(self.calls), 6)

    def test_plan_never_connects(self):
        self.assertEqual(m.main(['plan', 'MyPaper'])['changes'], 0)
        self.assertEqual(m.main(['create', 'MyPaper'])['changes'], 0)
        m.api.assert_not_called()
        m.preflight.assert_not_called()
        m.Drive.assert_not_called()

    def test_refuse_existing_repository_and_config(self):
        self.init()
        with self.assertRaises(m.Stop):
            self.init()
        m.api.return_value = {'id': 100}
        with self.assertRaises(m.Stop):
            self.create('Taken')
        self.assertFalse(self.calls)

    def test_changed_binding(self):
        self.init()
        m.preflight.return_value = dict(BINDING, fingerprint='f'*64), HOST, MAIN, CLOUD, {}, m.synthetic_parameters()
        with self.assertRaises(m.Stop):
            self.create('Blocked')
        self.assertFalse(self.calls)

    def test_stale_output_never_archived(self):
        self.init()
        with patch.object(m, 'finish', return_value=4):
            with self.assertRaises((RuntimeError, KeyError)):
                self.create('Stale')
        self.assertEqual(len(self.calls), 2)
        self.assertFalse(any('-Run-' in obj[1] for obj in self.drive.files.values()))


class RealChecks(unittest.TestCase):
    def test_reject_moved_drive_home(self):
        drive = m.Drive.__new__(m.Drive)
        drive.drive = Mock()
        drive.owner = 'owner@example.invalid'
        name = 'ResearchFerry-Papers-90'
        fid = 'mock_home_folder'
        drive.drive.files().get().execute.return_value = dict(id=fid, name=name, mimeType=m.FOLDER,
                parents=['some_other_parent'], ownedByMe=True, trashed=False)
        drive.drive.files().list().execute.return_value = {'files': []}
        with self.assertRaisesRegex(m.Stop, 'Home moved'):
            drive.inspect(fid, name, 'root', m.FOLDER)
        drive.drive.permissions.assert_not_called()

    def test_changed_parameters_abort_init_before_drive(self):
        with patch.object(m, 'account', return_value=HOST), patch.object(m, 'head', side_effect=[MAIN, CLOUD]), \
             patch.object(m, 'blob', return_value=b'{}'), patch.object(m, 'Drive') as drive:
            with self.assertRaisesRegex(m.Stop, 'synthetic parameters'):
                m.main(['init', HOME, '--main', MAIN[0], '--cloud', CLOUD[0],
                        '--email', 'user@example.invalid', '--apply'])
            drive.assert_not_called()

    def test_reviewed_host(self):
        files = {k: ['100644', 'a'*40] for k in ('Dofiles/demo.json', 'Dofiles/project_request.json',
                 'Dofiles/managed.py', 'Dofiles/audit_managed.py', m.FLOW)}
        def source(base, commit, key):
            if key == 'Dofiles/drive.json':
                return b'{}' if commit == MAIN[0] else m.relay.dump(CFG).encode()
            return (m.ROOT / key).read_bytes()
        with patch.object(m, 'account', return_value=HOST), patch.object(m, 'tree', return_value=files), \
             patch.object(m, 'blob', side_effect=source), patch.object(m, 'head', side_effect=[MAIN, CLOUD]*3), \
             patch.object(m, 'api', return_value={'workflow_runs':[]}) as active:
            self.assertEqual(m.preflight(HOME, MAIN[0], CLOUD[0])[0]['service'], SERVICE)
            active.return_value = {'workflow_runs': [{'status':'queued'}]}
            with self.assertRaises(m.Stop):
                m.preflight(HOME, MAIN[0], CLOUD[0])
            files['Dofiles/manager_retired.json'] = ['100644','c'*40]
            with self.assertRaises(m.Stop):
                m.preflight(HOME, MAIN[0], CLOUD[0])

    def test_a_skipped_job_is_not_success(self):
        run = dict(id=3, run_attempt=2, head_sha=CLOUD[0], head_branch=m.BRANCH,
                   path=m.FLOW, status='completed', conclusion='success', actor={'id': 16},
                   triggering_actor={'id': 16}, event='push', repository=HOST)
        j = dict(run_id=3, run_attempt=2, name='audit_paper', head_sha=CLOUD[0],
                 conclusion='skipped', status='completed')
        with patch.object(m, 'api', side_effect=[{'workflow_runs':[run]}, {'jobs':[j]}]):
            with self.assertRaises(m.Stop):
                m.finish('repos/' + HOME, HOST, CLOUD[0], 'audit_paper')

    def test_push_refuses_concurrent_changes(self):
        with patch.object(m, 'head', return_value=CLOUD), \
             patch.object(m, 'api', side_effect=[{'sha': 'a'*40}, {'sha': 'b'*40}]) as calls:
            with self.assertRaises(m.Stop):
                m.push('repos/' + HOME, MAIN, {'file.txt': b'example'}, 'register')
            self.assertEqual(calls.call_count, 2)

    def test_public_host_refused(self):
        with patch.object(m, 'api', side_effect=[dict(type='User', login='FixtureOwner', id=16),
                                                 dict(HOST, private=False)]):
            with self.assertRaises(m.Stop):
                m.preflight(HOME, MAIN[0])


if __name__ == '__main__':
    unittest.main()
