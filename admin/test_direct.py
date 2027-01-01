"""Offline direct-provisioning tests. No real tokens, project IDs or network calls."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import base64
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import create_project as direct
import identity
import start

sys.path.insert(0, str(start.ROOT/'Dofiles'))
import build_demo
import drive_direct
import project_io
import project_report


class DirectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.cfg = dict(owner='ExampleOwner', owner_id='1234', template='PrivateBase',
                        template_id='12345', reviewed_main_sha='a'*40,
                        email='test@example.invalid', project_id='example-test-42',
                        project_number='123456')
        self.config = self.tmp/'owner.json'
        self.config.write_text(json.dumps(self.cfg))
        self.args = SimpleNamespace(config=self.config, state=self.tmp/'private',
                                    title='ExampleStudy', apply=True, create_cloud=False)
        self.params = direct.synthetic_parameters()
        self.gh_calls = []
        self.repo = dict(id=12345, full_name='ExampleOwner/PrivateBase', private=True,
                         default_branch='main', owner={'id':1234}, archived=False,
                         fork=False, is_template=True)
        self.child = dict(self.repo, id=12346, full_name='ExampleOwner/ExampleStudy',
                          is_template=False, html_url='https://example.invalid/study')
        self.cloud = dict(projectId=self.cfg['project_id'], projectNumber='123456',
                          lifecycleState='ACTIVE', labels={'research-ferry':'template-12345'})
        self.drive = Mock()
        self.drive.files().list().execute.return_value = {'files':[]}
        self.uploads = {}
        self.ids = {}
        self.grants = []
        self.drive.files().create.side_effect = self.create
        self.drive.permissions().create.side_effect = self.grant
        self.drive.files().get_media.side_effect = self.readback
        self.enterContext(patch.object(socket.socket, 'connect', side_effect=AssertionError('network')))
        self.enterContext(patch.object(subprocess, 'run', side_effect=self.patch_ref))
        self.enterContext(patch.object(start,'gh', side_effect=self.gh))
        self.enterContext(patch.object(direct,'gh', side_effect=self.gh))
        self.gcloud = self.enterContext(patch.object(start,'gcloud', side_effect=self.cloud_read))
        self.enterContext(patch.object(direct,'drive_session', return_value=self.drive))
        self.ensure = self.enterContext(patch.object(direct,'ensure', side_effect=identity.plan))
        self.enterContext(patch.object(direct.time,'sleep', side_effect=AssertionError('unexpected poll')))
        self.enterContext(patch.dict(sys.modules, {'googleapiclient.http':SimpleNamespace(
            MediaIoBaseUpload=lambda buf, **kwargs: buf.getvalue())}))
        self.run_sha = 'd'*40
        self.job = dict(run_id=75, head_sha=self.run_sha, run_attempt=1, name='drive_data', conclusion='success')
        self.main_tree = 'e'*40
        self.report = None
        self.stdout = self.enterContext(redirect_stdout(StringIO()))

    def cloud_read(self, *parts):
        if parts[:2]==('auth','list'):
            return [{'account':self.cfg['email']}]
        if parts==('projects','describe',self.cfg['project_id']):
            return self.cloud
        raise AssertionError(parts)

    def gh(self, path, body=None):
        self.gh_calls.append((path,body))
        if path=='user':
            return dict(id=1234, login='ExampleOwner', type='User')
        if path=='repos/ExampleOwner/PrivateBase':
            return self.repo
        if path=='repos/ExampleOwner/PrivateBase/branches/main':
            return {'commit':dict(sha='a'*40,commit={'tree':{'sha':'e'*40}})}
        if path=='repos/ExampleOwner/PrivateBase/contents/'+direct.PARAMETERS+'?ref='+'a'*40:
            return dict(type='file',encoding='base64',content=base64.b64encode(self.params).decode())
        if path=='repos/ExampleOwner/PrivateBase/generate':
            self.assertEqual(body, dict(owner='ExampleOwner',name='ExampleStudy',
                                        private=True,include_all_branches=False))
            return self.child
        if path=='repos/ExampleOwner/ExampleStudy':
            return self.child
        self.assertTrue(path.startswith('repos/ExampleOwner/ExampleStudy/'))
        if path.endswith(('/branches/main','/branches/research-cloud')):
            return {'commit':dict(sha='b'*40,commit={'tree':{'sha':self.main_tree}})}
        if path.endswith('/git/refs'):
            self.assertEqual(body, {'ref':'refs/heads/research-cloud','sha':'b'*40})
            return {}
        if path.endswith('/git/trees'):
            self.assertEqual(body['base_tree'],'e'*40)
            entries = {x['path']:json.loads(x['content']) for x in body['tree']}
            self.assertEqual(set(entries), {'Dofiles/drive.json','Dofiles/project_request.json'})
            drive_direct.validate_config(entries['Dofiles/drive.json'])
            self.req = entries['Dofiles/project_request.json']
            project_io.validate_request(self.req)
            self.assertEqual(self.req['previous_zip'],sha256(self.uploads['Latest.zip']).hexdigest())
            for spec in self.req['files']:
                name=Path(spec['path']).name
                self.assertEqual(spec['id'],self.ids[name])
                self.assertEqual(spec['sha256'],sha256(self.uploads[name]).hexdigest())
            return {'sha':'f'*40}
        if path.endswith('/git/commits'):
            self.assertEqual(body['parents'],['b'*40])
            self.assertTrue(body['message'].startswith('[drive-data] '))
            return {'sha':self.run_sha}
        if path.endswith('/actions/runs?event=push&head_sha='+self.run_sha):
            return {'workflow_runs':[dict(head_sha=self.run_sha, head_branch='research-cloud',
                event='push',repository={'id':12346},path='.github/workflows/reproduce.yml',
                id=75,run_attempt=1,status='completed',conclusion='success',
                html_url='https://example.invalid/run')]}
        if path.endswith('/actions/runs/75/jobs'):
            return {'jobs':[self.job]}
        raise AssertionError(path)

    def patch_ref(self, args, **kw):
        self.assertIn('PATCH',args)
        self.assertIn('repos/ExampleOwner/ExampleStudy/git/refs/heads/research-cloud',args)
        self.assertEqual(json.loads(kw['input']),{'force':False,'sha':self.run_sha})
        return SimpleNamespace(returncode=0,stdout=json.dumps({'object':{'sha':self.run_sha}}))

    def create(self, *, body, fields, media_body=None):
        name = body['name']
        self.assertNotIn(name, self.ids)
        self.ids[name] = 'mock-object-'+str(len(self.ids))
        value = dict(id=self.ids[name], parents=body['parents'], name=name, ownedByMe=True)
        if media_body is not None:
            self.uploads[name] = media_body
            value.update(sha256Checksum=sha256(media_body).hexdigest())
        return Mock(execute=lambda:value)

    def grant(self, *, fileId, body, sendNotificationEmail, fields):
        self.assertFalse(sendNotificationEmail)
        self.assertEqual(body['emailAddress'],'paper-12346@example-test-42.iam.gserviceaccount.com')
        self.grants.append((fileId,body['role']))
        return Mock(execute=lambda:body)

    def readback(self, *, fileId):
        self.assertEqual(fileId,self.ids['Latest.zip'])
        metrics = dict(tables=[dict(rows=120,columns=4,numeric=4,missing=0)]*3, match=True,
                       fit=dict(n=120, groups=30, ols=0.3185284150156413, fe=-0.3753472222222222,
                                intercept=13.084284845324992))
        self.report = project_report.pack(self.req, metrics, self.run_sha, self.job['run_id'])
        return Mock(execute=lambda:self.report)

    def test_changed_parameters_no_external_writes(self):
        self.params = b'{}'
        with self.assertRaisesRegex(RuntimeError, 'synthetic parameters'):
            direct.run_project(self.args)
        self.assertFalse(any(body for _,body in self.gh_calls))
        self.assertFalse(self.args.state.exists())
        self.ensure.assert_not_called()

    def test_direct_isolated_end_to_end(self):
        direct.run_project(self.args)
        self.assertEqual(len(self.ids), 1+12+2+5)
        self.assertEqual(set(self.uploads), {'demo.xlsx','demo.mat','demo.dta','parameters.json','Latest.zip'})
        self.assertEqual(self.grants,[(self.ids['ExampleStudy'],'reader'),(self.ids['Latest.zip'],'writer')])
        self.assertEqual((self.args.state/'12346-75.zip').read_bytes(), self.report)
        self.assertIn('VERIFIED', self.stdout.getvalue())
        with self.assertRaises(FileExistsError):
            direct.run_project(self.args)
        self.assertEqual(sum(url.endswith('/generate') for url,_ in self.gh_calls),1)

    def test_no_writes_if_wrong_owner_project_or_source(self):
        for obj,changes in [(self.repo,{'private':False}), (self.repo,{'is_template':False}),
                            (self.repo,{'id':778}), (self.cloud,{'labels':{}}),
                            (self.cloud,{'projectNumber':'423'})]:
            with self.subTest(changes=changes), patch.dict(obj,changes), self.assertRaises(RuntimeError):
                direct.run_project(self.args)
        self.assertFalse(any(body for _,body in self.gh_calls))
        self.assertFalse(self.args.state.exists())
        self.ensure.assert_not_called()

    def test_visible_drive_collision(self):
        self.drive.files().list().execute.return_value = {'files':[{'id':'mock-existing'}]}
        with self.assertRaisesRegex(RuntimeError,'conflict'):
            direct.run_project(self.args)
        self.assertFalse(any(body for _,body in self.gh_calls))
        self.ensure.assert_not_called()

    def test_wrong_tree_cannot_be_given_permissions(self):
        self.main_tree='f'*40
        with self.assertRaisesRegex(RuntimeError,'Template tree mismatch'):
            direct.run_project(self.args)
        self.assertEqual(self.grants,[])
        self.ensure.assert_not_called()

    def test_wrong_attempt_does_not_create_archive(self):
        self.job['run_attempt']=2
        with self.assertRaisesRegex(RuntimeError,'live job'):
            direct.run_project(self.args)
        self.assertFalse(any(self.args.state.glob('*.zip')))
        self.assertIsNone(self.report)

    def test_bootstrap_requires_explicit_owner_and_mode(self):
        self.args.apply=False
        self.args.create_cloud=True
        start.initialize(self.args)
        self.assertEqual(self.gh_calls,[])
        self.gcloud.assert_not_called()
        self.args.apply=True
        with self.assertRaisesRegex(RuntimeError,'project_number'):
            start.initialize(self.args)
        self.gcloud.assert_not_called()
        self.config.write_text(json.dumps(dict(self.cfg, project_number='NEW')))
        with patch.object(start,'gcloud',side_effect=[[{'account':self.cfg['email']}],None,self.cloud]) as proc:
            start.initialize(self.args)
            self.assertEqual(proc.call_count,3)
            self.assertEqual(proc.call_args_list[1].args,('projects','create', self.cfg['project_id'],
                             '--name=ResearchFerry','--labels=research-ferry=template-12345'))
            self.assertIn('PROJECT_CREATED',self.stdout.getvalue())

    def test_load_existing_project_template(self):
        apis=[{'config':{'name':n}} for n in identity._APIS]
        with patch.object(start,'gcloud',side_effect=[[{'account':self.cfg['email']}],self.cloud,apis]), \
                patch.object(identity,'ensure',side_effect=identity.plan) as ensure:
            start.initialize(self.args)
        self.assertEqual(ensure.call_args.args,('example-test-42','123456','ExampleOwner','1234','PrivateBase','12345'))
        self.assertIn('IDENTITY_READY',self.stdout.getvalue())


if __name__=='__main__':
    unittest.main()
