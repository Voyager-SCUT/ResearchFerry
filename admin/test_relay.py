"""Synthetic integration checks for the unprivileged side of the project manager."""
import json,sys,tempfile,unittest
from pathlib import Path
import relay as r
sys.path.insert(0,str(r.BASE/'Dofiles'))

class Checks(unittest.TestCase):
    def test_title(self):
        self.assertEqual(r.plan('养老金改革时序')['repo'],'paper-01d3ce64e63d')
        self.assertTrue(r.plan('Example')['private'])
        self.assertFalse(r.plan('Example')['include_all_branches'])
        self.assertNotEqual(r.plan('论文甲')['repo'],r.plan('论文乙')['repo'])
        for t in ['..','ResearchFerry','../X','A/B','  ','x\ny']:
            with self.assertRaises(ValueError):r.plan(t)

    def test_reserved_names_have_no_active_target(self):
        for name in ('ResearchDemo', 'RESEARCHDEMO', ' ｒｅｓｅａｒｃｈｄｅｍｏ ',
                     'ResearchFerry', 'admin', 'settings'):
            with self.assertRaises(ValueError):
                r.plan(name)

    def test_reserved_registration_and_snapshot_blocked(self):
        with self.assertRaises(ValueError):
            r.rid('0')
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)
            fields={k:'example-folder-'+str(i) for i,k in enumerate(r.FIELDS)}
            files=dict(zip(('demo.xlsx','demo.dta','demo.mat'),('example-file-1','example-file-2','example-file-3')))
            for name in ('ResearchFerry','ResearchDemo'):
                src=f/(name+'.json')
                r.write(src,dict(title=name,repo_id='1234567',files=files,**fields))
                with self.assertRaises(ValueError):
                    r.register(src,f/'in',f/'out')
                self.assertFalse((f/'out').exists())
                project=dict(title=name,repo=name,repo_id='1234567',**fields)
                requests=dict(request_id='init-1234567',files=[])
                folder=f/name
                folder.mkdir()
                r.write(folder/r.NAMES[0],project)
                r.write(folder/r.NAMES[1],requests)
                (folder/r.NAMES[2]).write_text('# fixture')
                with self.assertRaises(ValueError):
                    r.snapshot(folder,'1234567','a'*40,f/'run.json')
                self.assertFalse((f/'run.json').exists())
            with self.assertRaises(ValueError):
                r.seed('0',fields['project_folder'],f/'seed')
            self.assertFalse((f/'seed').exists())
        print('RESERVED_PROJECT_BLOCKED')

    def test_project_layout(self):
        expected = ['Literature', 'Manuscript', 'Appendix', 'Raw_data', 'Working_data', 'Dofiles', 'Figures', 'Tables', 'Results', 'Submission', 'Revision', 'Temp_files']
        for title in ('PaperExample', '城市与养老'):
            spec = r.plan(title)
            self.assertEqual(spec['folders'], expected)
            self.assertEqual(len(set(spec['folders'])), 12)
            self.assertEqual(spec['figures'], ['CN_BW', 'EN_CR'])
            for d in expected:
                self.assertTrue((r.BASE / d).is_dir(), d)
                if d not in ('Dofiles', 'Figures'):
                    self.assertTrue((r.BASE / d / '.gitkeep').is_file(), d)
            for d in spec['figures']:
                self.assertTrue((r.BASE / 'Figures' / d / '.gitkeep').is_file(), d)

    def test_registration(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)
            ids=['example-folder-'+str(i) for i in range(7)]
            details={'title':'Example','repo_id':'1234567',**dict(zip(r.FIELDS,ids)),
                     'files':dict(zip(['demo.xlsx','demo.dta','demo.mat'],ids[4:]))}
            data=r.seed('1234567',ids[0],f/'input')
            self.assertEqual(data['fit']['n'],120)
            self.assertEqual(data['fit']['groups'],30)
            r.write(f/'meta.json',details)
            reg=r.register(f/'meta.json',f/'input',f/'paper')
            self.assertEqual(reg['request'],'init-1234567')
            (f/'paper'/r.NAMES[2]).write_bytes((r.BASE/'Dofiles/project_analysis.py').read_bytes())
            run=r.snapshot(f/'paper','1234567','a'*40,f/'run.json')
            self.assertEqual(run['request_id'],reg['request'])
            with self.assertRaises(ValueError):r.snapshot(f/'paper','789','a'*40,f/'bad-run.json')
            with self.assertRaises(ValueError):r.snapshot(f/'paper','1234567','short',f/'bad-run.json')
            bad=dict(details,project_folder='different-root-99')
            r.write(f/'bad.json',bad)
            with self.assertRaises(ValueError):r.register(f/'bad.json',f/'input',f/'bad')
            bad=dict(details,latest_file=ids[0])
            r.write(f/'dup.json',bad)
            with self.assertRaises(ValueError):r.register(f/'dup.json',f/'input',f/'dup')
            with self.assertRaises(FileExistsError):r.seed('1234567',ids[0],f/'input')
            print('PAPER_REGISTRATION_TESTS_VERIFIED')

if __name__=='__main__':unittest.main()
