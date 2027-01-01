"""All projects, IDs, jobs and logs in this suite are synthetic."""
import json
from pathlib import Path
import tempfile
import unittest

from dispatch import LIMIT, digest, dump, plan, stage
import receipt


class Routes(unittest.TestCase):
    def test_read_only(self):
        self.assertEqual(plan("analysis")["route"], "chat")
        self.assertEqual(plan("demo",data="synthetic")["route"], "chat")
        self.assertEqual(plan("demo",data="synthetic",goal="formal")["route"], "selftest")
        a=plan("selftest",data="synthetic",preview=True)
        self.assertEqual(a["status"],"preview")
        self.assertFalse(a["side_effects"])
        self.assertFalse(a["writeback"])

    def test_never_substitute(self):
        for args in [dict(task="analysis",target="actions"),dict(task="panel",data="drive"),
                     dict(task="demo",data="drive"),dict(task="panel",data="restricted"),
                     dict(task="panel",data="drive",target="chat",writeback=True),
                     dict(task="selftest",data="synthetic",writeback=True),
                     dict(task="analysis",session_ready=False)]:
            self.assertEqual(plan(**args)["route"],"blocked")
        for engine in ["matlab","stata"]:
            self.assertEqual(plan(engine,data="synthetic")["route"],"blocked")
            self.assertEqual(plan(engine,data="synthetic",native_ready=True)["route"],engine)
            self.assertEqual(plan(engine,data="session",native_ready=True)["route"],"blocked")
        with self.assertRaises(ValueError):
            plan("analysis", writeback="false")

    def test_limits_and_routes(self):
        for dep in ["direct","managed"]:
            args=dict(task="panel",data="drive",deployment=dep,writeback=True)
            self.assertEqual(plan(**args,count=3,size=LIMIT)["route"],dep+"-panel")
            for n,size in [(4,1),(3,0),(0,12),(1,LIMIT+1)]:
                self.assertEqual(plan(**args,count=n,size=size)["route"],"blocked")

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d=Path(tmp.name)
        self.opts=dict(task="panel",goal="formal",data="drive",count=1,size=25,
                       deployment="direct",writeback=True)
        f=dict(path="Raw_data/test.xlsx",format="xlsx",id="syntheticID01",sha256="b"*64)
        self.obs=dict(owner_verified=True,private=True,queue_idle=True,scope_verified=True,
                      authorized=True,request_unused=True,branch="research-cloud",
                      deployment="direct",head="1"*40,repo_id="42",request_id="run-42-T1",
                      previous_zip="f"*64,archive_sha256="f"*64,files=[dict(f,size=25)])
        self.req=dict(request_id="run-42-T1",mode="describe",files=[f],previous_zip="f"*64)
        (self.d/"project_request.json").write_bytes(dump(self.req))

    def test_stage_panel(self):
        title,files=stage(self.opts,self.obs,self.d)
        self.assertEqual(title,"[drive-data] run-42-T1")
        self.assertEqual(list(files),["Dofiles/project_request.json"])
        self.assertEqual(json.loads(next(iter(files.values()))),self.req)
        raw=dump({"repo_id":"42"})
        (self.d/"project.json").write_bytes(raw)
        (self.d/"project_analysis.py").write_bytes(b"raise AssertionError('not executed')")
        opts=dict(self.opts,deployment="managed")
        obs=dict(self.obs,deployment="managed",source_commit="7"*40,registry_sha256=digest(raw))
        title,files=stage(opts,obs,self.d)
        self.assertEqual(title,"[paper-run] run-42-T1")
        self.assertEqual(len(files),4)
        job=json.loads(files["Dofiles/manager_run.json"])
        self.assertEqual(job["request_sha256"],digest(dump(self.req)))
        self.assertEqual(job["repo_commit"],obs["source_commit"])
        with self.assertRaises(ValueError):
            stage(opts,dict(obs,registry_sha256="0"*64),self.d)

    def test_stage_simulation(self):
        for deployment in ["direct","managed"]:
            opts=dict(task="demo",data="synthetic",deployment=deployment,writeback=True)
            f=dict(self.obs["files"][0],path="Raw_data/parameters.json")
            obs=dict(self.obs,deployment=deployment,files=[f])
            title,files=stage(opts,obs,self.d)
            self.assertEqual(title,"[demo-run] run-42-T1")
            self.assertEqual(list(files),["Dofiles/demo_run.json"])
            self.assertEqual(json.loads(files["Dofiles/demo_run.json"])["input_sha256"],f["sha256"])
            with self.assertRaises(ValueError):
                stage(opts,dict(obs,files=[dict(f,size=4097)]),self.d)

    def test_refuse_stale_or_unapproved(self):
        for key in ("owner_verified","private","queue_idle","scope_verified","authorized","request_unused"):
            with self.assertRaises(ValueError):
                stage(self.opts,dict(self.obs,**{key:False}),self.d)
        for change in [dict(branch="main"),dict(request_id="[demo-run]"),dict(archive_sha256=None),
                       dict(files=[dict(self.obs["files"][0],sha256="a"*64)])]:
            with self.assertRaises(ValueError):
                stage(self.opts,dict(self.obs,**change),self.d)
        with self.assertRaises(ValueError):
            stage(dict(self.opts,preview=True),self.obs,self.d)
        for path in ["Raw_data/../test.xlsx","Raw_data/test.dta"]:
            self.req["files"][0]["path"]=self.obs["files"][0]["path"]=path
            (self.d/"project_request.json").write_bytes(dump(self.req))
            with self.assertRaises(ValueError):
                stage(self.opts,self.obs,self.d)

    def test_receipt(self):
        meta=dict(id=77,run_attempt=2,head_sha="7"*40,head_branch="main",event="push",
                  path=".github/workflows/reproduce.yml",repository=dict(id=42),
                  status="completed",conclusion="success")
        (self.d/"run.json").write_bytes(dump(meta))
        jobs=[dict(id=k,name=name,run_id=77,run_attempt=2,head_sha="7"*40,
                   status="completed",conclusion="success") for k,name in enumerate(["selftest","simulation"],1)]
        (self.d/"jobs.json").write_bytes(dump({"jobs":jobs}))
        (self.d/"1.log").write_text("DISPATCH_TESTS_OK count=10\nPROJECT_OFFLINE_TEST_OK\n")
        (self.d/"2.log").write_text("CLEAN_REBUILD_OK\nPAIRED_RESULTS_VERIFIED rows=120 outcomes=3\n"
                                    "RESEARCH_DEMO_INPUT_VERIFIED "+"b"*64)
        args=(self.d,"selftest",42,"7"*40,"main",77)
        r=receipt.verify(*args,2)
        self.assertFalse(r["drive_readback"])
        self.assertEqual(r["dispatch_checks"],10)
        with self.assertRaises(ValueError):
            receipt.verify(*args,1)
        with self.assertRaises(ValueError):
            receipt.verify(*args,2,archive=self.d/"fake.zip")
        jobs[1]["conclusion"]="skipped"
        (self.d/"jobs.json").write_bytes(dump({"jobs":jobs}))
        with self.assertRaises(ValueError):
            receipt.verify(*args,2)

    def test_mismatched_drive_readback(self):
        meta=dict(id=33,run_attempt=1,head_sha="9"*40,head_branch="research-cloud",event="push",
                  path=".github/workflows/reproduce.yml",repository=dict(id=42),
                  status="completed",conclusion="success")
        (self.d/"run.json").write_bytes(dump(meta))
        j=dict(id=1,name="drive_data",run_id=33,run_attempt=1,head_sha="9"*40,
               status="completed",conclusion="success")
        (self.d/"jobs.json").write_bytes(dump({"jobs":[j]}))
        args=(self.d,"direct-panel",42,"9"*40,"research-cloud",33,1)
        log="PROJECT_FILE_VERIFIED 1\nPROJECT_AGGREGATES_VERIFIED "+"f"*64+"\nPROJECT_DRIVE_READBACK_VERIFIED "
        (self.d/"1.log").write_text(log+"a"*64)
        with self.assertRaises(ValueError):
            receipt.verify(*args)
        (self.d/"1.log").write_text(log+"f"*64)
        self.assertTrue(receipt.verify(*args)["drive_readback"])
        self.assertFalse(receipt.verify(*args)["archive_verified"])

